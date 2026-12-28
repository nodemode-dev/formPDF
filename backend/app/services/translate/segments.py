import json
import re
from collections import Counter

from pypdf import PdfWriter
from pypdf.generic import ContentStream, DecodedStreamObject, DictionaryObject, NameObject

from app.services.pdf import core, items, layout, ocr, textedit
from app.services.pdf.content import interp

from . import lib
from .flow import WIDE, Flow, reading_order

ONLY_ADDRESS = re.compile(r"^(?:https?://\S+|www\.\S+|[\w.+-]+@[\w-]+\.[\w.-]+)$")
LITERAL = re.compile(r"\{([1-9]\d*)\}")
CODE = re.compile(r"\{([1-9]\d*)\}")
NUMBER = re.compile(r"^(\d{1,3})\.\s+")
TYPES = {"b": "xlf:b", "i": "xlf:i", "sup": "xlf:sup", "sub": "xlf:sub"}
KEYS = ("b", "i", "sup", "sub")


def _look(run: dict) -> tuple:
    cite = run.get("cite")
    return tuple([bool(run.get(k)) for k in KEYS] + [run.get("color"), json.dumps(cite, sort_keys=True) if cite else None])


def _style(look: tuple) -> dict:
    out = {k: True for k, on in zip(KEYS, look) if on}
    if look[4]:
        out["color"] = look[4]
    if look[5]:
        out["cite"] = json.loads(look[5])
    return out


def base_look(runs: list[dict]) -> tuple:
    count: Counter = Counter()
    for r in runs:
        if not r.get("sup") and not r.get("sub") and not r.get("cite"):
            count[_look(r)] += len(r["t"].strip())
    return count.most_common(1)[0][0] if count else _look(runs[0] if runs else {})


def cut(runs: list[dict], language: str) -> tuple[list[dict], tuple]:
    """A paragraph's runs as sentences: {"source", "codes", "look", "after"}, where anything set apart from the paragraph's
    main look is a numbered code and a raised or lowered mark is one code of its own."""
    whole = "".join(r["t"] for r in runs)
    text = "".join(re.sub(r"\S", ")", r["t"]) if r.get("sup") or r.get("sub") or r.get("cite") else r["t"] for r in runs)
    looks = [_look(r) for r in runs for _ in r["t"]]
    base = base_look(runs)
    out = []
    at = 0
    for unit in lib.part("engine").split(text):
        body = unit["text"]
        if unit.get("kind", "sentence") != "sentence" or not body.strip():
            if out and unit.get("kind") != "sentence":
                out[-1]["after"] += body
            continue
        start = text.find(body, at)
        if start < 0:
            start = at
        end = start + len(body)
        if out:
            out[-1]["after"] = text[at:start]
        at = end
        out.append({**_coded(whole[start:end], looks[start:end], base), "after": ""})
    return out, base


def _coded(body: str, looks: list[tuple], base: tuple) -> dict:
    spans: list[list] = []
    for i, look in enumerate(looks):
        if spans and spans[-1][2] == look:
            spans[-1][1] = i + 1
        else:
            spans.append([i, i + 1, look])
    whole = {s[2] for s in spans if body[s[0]:s[1]].strip()}
    if len(whole) == 1 and not any(next(iter(whole))[k] for k in (2, 3, 5)):
        look = next(iter(whole))
        return {"source": body, "codes": {}, "look": None if look == base else _style(look)}
    taken = {int(n) for n in LITERAL.findall(body)}
    number = 0

    def fresh() -> int:
        nonlocal number
        number += 1
        while number in taken:
            number += 1
        return number

    text, codes = "", {}
    for a, b, look in spans:
        piece = body[a:b]
        core_text = piece.strip()
        if look == base or not core_text:
            text += piece
            continue
        lead, tail = piece[:len(piece) - len(piece.lstrip())], piece[len(piece.rstrip()):]
        style = _style(look)
        kind = next((TYPES[k] for k in KEYS if style.get(k)), "formpdf:color")
        if look[5] or ((look[2] or look[3]) and len(core_text) <= 6):
            n = fresh()
            codes[str(n)] = {"kind": "empty", "type": "fmt", "subtype": kind, "equiv": core_text, "data": core_text, "style": style}
            text += f"{lead}{{{n}}}{tail}"
            continue
        n, m = fresh(), fresh()
        codes[str(n)] = {"kind": "open", "pair": m, "type": "fmt", "subtype": kind, "style": style}
        codes[str(m)] = {"kind": "close", "pair": n}
        text += f"{lead}{{{n}}}{core_text}{{{m}}}{tail}"
    return {"source": text, "codes": codes, "look": None}


def uncoded(text: str, codes: dict, base: tuple, look: dict | None = None) -> list[dict]:
    """The runs a translated text stands for. A code left out loses its formatting, never the words around it."""
    ground = look if look is not None else _style(base)
    out: list[dict] = []
    open_: list[str] = []

    def put(t: str, style: dict) -> None:
        if not t:
            return
        if out and {k: v for k, v in out[-1].items() if k != "t"} == style:
            out[-1]["t"] += t
        else:
            out.append({"t": t, **style})

    def now() -> dict:
        return codes[open_[-1]]["style"] if open_ else ground

    at = 0
    for m in CODE.finditer(text):
        c = codes.get(m.group(1))
        if c is None:
            continue
        put(text[at:m.start()], now())
        at = m.end()
        if c["kind"] == "open":
            if f"{{{c['pair']}}}" in text[at:]:
                open_.append(m.group(1))
        elif c["kind"] == "close":
            if str(c["pair"]) in open_:
                open_.remove(str(c["pair"]))
        else:
            put(c.get("equiv") or "", c.get("style") or ground)
    put(text[at:], now())
    return out


def own_codes(target: str, source: str) -> str:
    """A translation remembered from another sentence, without the codes this sentence does not have."""
    mine = set(CODE.findall(source))
    if mine.issuperset(CODE.findall(target)):
        return target
    out = CODE.sub(lambda m: m.group() if m.group(1) in mine else "\0", target)
    return re.sub(r"\s*\0(?=\s|[.,;:!?)]|$)|\0", "", out).strip()


def with_content(target: str, codes: dict) -> tuple[str, list[str]]:
    """The translation with every citation, note mark or other code that stands for words put back at the end of its sentence, and what was put back."""
    lost = [n for n, c in codes.items() if c["kind"] == "empty" and f"{{{n}}}" not in target]
    if not lost or not target.strip():
        return target, []
    body = target.rstrip()
    stop = re.search(r"[.!?…。！？؟।]*$", body).start()
    back = "".join(("" if codes[n].get("subtype") in (TYPES["sup"], TYPES["sub"]) else " ") + f"{{{n}}}" for n in lost)
    return body[:stop] + back + body[stop:], [codes[n].get("equiv") or "" for n in lost]


def _translatable(text: str) -> bool:
    t = text.strip()
    return any(c.isalpha() for c in t) and not ONLY_ADDRESS.match(t) and not (len(t) == 1 and t.isascii())


def _nested(page, w) -> int:
    return sum(1 for g in interp.walk(page, w).glyphs if g.where and g.text.strip() and g.render != 3)


def open_layer(w: PdfWriter, page) -> None:
    """Puts the recognised text of a scan, which formpdf keeps in a form of its own, among the page's own operators."""
    if not ocr.has_layer(page):
        return
    res, xo = items._resources(page)
    fonts = res.get("/Font")
    fonts = DictionaryObject(fonts.get_object()) if fonts is not None else DictionaryObject()
    arr = items._entries(w, page)
    for i, ref in enumerate(arr):
        if ocr.KEY not in ref.get_object():
            continue
        outer = ContentStream(ref.get_object(), w).operations
        name = next((o[0] for o, op in outer if op == b"Do"), None)
        if name is None or name not in xo:
            continue
        form = xo[name].get_object()
        own = form.get("/Resources", DictionaryObject()).get_object().get("/Font", DictionaryObject()).get_object()
        for f in own:
            fonts[NameObject(f"/FpL{i}_{str(f)[1:]}")] = own.raw_get(f)
        inner = [([NameObject(f"/FpL{i}_{str(o[0])[1:]}"), *o[1:]] if op == b"Tf" else o, op) for o, op in ContentStream(form, w).operations]
        cs = ContentStream(None, w)
        cs.operations = [x for step in outer for x in (inner if step[1] == b"Do" else [step])]
        new = DecodedStreamObject()
        new.set_data(cs.get_data())
        arr[i] = w._add_object(new)
        del xo[name]
    res[NameObject("/Font")] = fonts


def extract(path, language: str, passwords: list[str] | None = None, progress=None, cancelled=lambda: False) -> dict:
    r = core.reader(path, passwords)
    w = PdfWriter(clone_from=r)
    paras: list[dict] = []
    segs: list[dict] = []
    notes: list[dict] = []
    raw: list[dict] = []
    total = len(w.pages)
    rtl = lib.is_rtl(language)

    def take(pid: str, page: int, key: str, runs: list[dict], **more) -> None:
        text = "".join(x["t"] for x in runs)
        if not _translatable(text):
            return
        kinds = {(x.get("cite") or {}).get("kind") for x in runs if x["t"].strip()}
        if None not in kinds:
            segs.append({"id": f"{pid}.1", "source": text, "target": text, "state": "approved", "origin": None, "score": None,
                         "note": f"A {'bibliography entry' if 'bib' in kinds else 'citation'}; its language follows the citation style.", "locked": True, "page": page, "para": pid, "codes": {}})
            return
        number = NUMBER.match(text) if not more.get("list") else None
        if number:
            runs = _drop(runs, number.end())
            more["number"] = int(number.group(1))
            more["hang"] = max(more.get("hang") or 0, 0.62 * len(number.group(1)) + 0.45)
        cuts, base = cut(runs, language)
        ids = []
        for k, c in enumerate(cuts, 1):
            sid = f"{pid}.{k}"
            ids.append(sid)
            segs.append({"id": sid, "source": c["source"], "target": "", "state": "new", "origin": None, "score": None, "note": "", "locked": False,
                         "page": page, "para": pid, "codes": c["codes"], **({"look": c["look"]} if c["look"] is not None else {})})
        if ids:
            paras.append({"id": pid, "page": page, "key": key, "base": list(base), "segments": ids, "after": [c["after"] for c in cuts], **more})

    for n in range(1, total + 1):
        if cancelled():
            raise InterruptedError
        open_layer(w, w.pages[n - 1])
        pg = items.Page(w, n)
        ops, _ = pg.base_ops()
        it = interp.Interpreter(w, forms=False)
        it.run(ops, pg.res, interp.IDENTITY, (), 0, set())
        flow = Flow()
        found = textedit.detect(pg.page, w, it.out, flow)
        unread = [p for p in found if not p["editable"]]
        good = [p for p in found if p["editable"]]
        for k, i in enumerate(reading_order(good, rtl), 1):
            p = good[i]
            para, lines = p["paras"][0], p["_p"]
            text = [x for x in lines[0].glyphs if x.g.text.strip()]
            after = next((b.u0 for a, b in zip(text, text[1:]) if a.g.text == "."), None) if NUMBER.match("".join(r["t"] for r in para["runs"])) else None
            raw.append({"id": f"p{n}.{k}", "page": n, "key": p["key"], "runs": para["runs"], "lane": (n, p.get("_lane", -1)),
                        "full": lines[-1].u1 >= max(ln.u1 for ln in lines) - 2 * lines[0].size,
                        "more": {"size": p["font"]["size"], "align": para["align"], "lines": p["_lines"], "frames": [{"page": n, "key": p["key"]}],
                                 **({"first": flow.first(lines)} if flow.first(lines) else {}),
                                 **({"hang": round((after - lines[0].u0) / p["font"]["size"], 3)} if after else {}),
                                 **({"list": para["list"]} if para["list"] != "none" else {}), **({"scan": True} if flow.scan else {})}})
        for _, v in pg.items():
            if v.get("kind") != "text" or int(v.get("seq") or 0) > 0:
                continue
            for k, para in enumerate(items._shown(v)["paras"]):
                raw.append({"id": f"p{n}.i{v['id']}-{k}", "page": n, "key": f"item:{v['id']}:{k}", "runs": para["runs"], "lane": None, "full": False,
                            "more": {"size": v["font"]["size"], "align": para["align"], "lines": 1, "frames": [],
                                     **({"list": para["list"]} if para["list"] != "none" else {})}})
        if flow.scan:
            notes.append({"page": n, "kind": "scan", "text": "This page is a scan with recognised text. Its translation covers the words in the picture, so look at it closely."})
        elif not found and not pg.items():
            nested = _nested(pg.page, w)
            if nested:
                notes.append({"page": n, "kind": "nested", "text": "The words on this page sit inside a nested drawing, which formpdf cannot take apart yet, so they stay as they are."})
            elif any(d.kind in ("image", "form") for d in it.out.draws):
                notes.append({"page": n, "kind": "ocr", "text": "This page is a picture with no text in it. Recognise its text (OCR) first, then make the project again."})
        if unread:
            notes.append({"page": n, "kind": "unmapped", "count": len(unread),
                          "text": f"{len(unread)} place{'s' if len(unread) != 1 else ''} on this page use a font that does not say which characters it draws, so they stay as they are."})
        if progress:
            progress(n, total)
    for x in _whole(raw):
        take(x["id"], x["page"], x["key"], x["runs"], **x["more"])
    return {"pages": total, "paras": paras, "segments": segs, "notes": notes}


def _whole(raw: list[dict]) -> list[dict]:
    """Puts a paragraph that runs on in the next column or on the next page back together, as one paragraph with several frames."""
    out: list[dict] = []
    gone: set[int] = set()
    for i, a in enumerate(raw):
        if i in gone:
            continue
        out.append(a)
        at, end = i, a["page"]
        while a["lane"] is not None and a["more"]["lines"] > 1 and not a["more"].get("scan"):
            text = "".join(r["t"] for r in a["runs"]).rstrip()
            if not text or text[-1] in ".:!?;。！？؟।":
                break
            j = next((k for k in range(at + 1, len(raw)) if raw[k]["lane"] is not None and abs(raw[k]["more"]["size"] - a["more"]["size"]) < 0.3), None)
            b = raw[j] if j is not None else None
            if b is None or b["lane"] == a["lane"] or b["page"] > end + 1 or b["more"].get("list") or b["more"].get("scan"):
                break
            head = "".join(r["t"] for r in b["runs"]).lstrip()
            if not head or not (head[0].islower() or (a["full"] and head[0].isalpha() and b["more"]["lines"] > 1)):
                break
            runs = [dict(r) for r in a["runs"]]
            if text[-1] == "-" and head[0].islower():
                runs[-1]["t"] = runs[-1]["t"].rstrip()[:-1]
            elif not WIDE.match(text[-1]) or not WIDE.match(head[0]):
                runs[-1]["t"] = runs[-1]["t"].rstrip() + " "
            a.update(runs=runs + b["runs"], lane=b["lane"], full=b["full"])
            a["more"]["frames"] += b["more"]["frames"]
            end = b["page"]
            gone.add(j)
            at = j
    return out


def _drop(runs: list[dict], n: int) -> list[dict]:
    out = []
    for r in runs:
        if n >= len(r["t"]):
            n -= len(r["t"])
            continue
        out.append({**r, "t": r["t"][n:]})
        n = 0
    return out


def sample(path, passwords: list[str] | None = None, limit: int = 4000) -> str:
    from app.services import pdf as pdfsvc

    text = ""
    for page in pdfsvc.extract_text(path, None, passwords):
        text += " " + str(page.get("text") or "")
        if len(text) > limit:
            break
    return layout.CONTROL.sub("", text)[:limit].strip()
