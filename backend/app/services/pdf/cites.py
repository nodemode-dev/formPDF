import json
import math
import re
import shutil
import tempfile
import uuid
from html.parser import HTMLParser
from pathlib import Path

from pypdf import PdfWriter
from pypdf.generic import ArrayObject, DictionaryObject, NameObject, TextStringObject

from app.services import formcite
from . import actions, annot, bidi, citemark, core, items
from .content.fonts import FontInfo

KEY = NameObject("/FormpdfCite")
MARGIN = 54.0
LOW = 120.0
NOTHING = "There are no citations in this PDF yet"


class _Runs(HTMLParser):
    TAGS = {"i": "i", "em": "i", "b": "b", "strong": "b", "sup": "sup", "sub": "sub"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[tuple[str, dict]] = []
        self.runs: list[dict] = []

    def handle_starttag(self, tag, attrs) -> None:
        look = {self.TAGS[tag]: True} if tag in self.TAGS else {}
        css = str(dict(attrs).get("style") or "").replace(" ", "").lower()
        for want, key in (("font-style:italic", "i"), ("font-weight:bold", "b"), ("vertical-align:super", "sup"), ("vertical-align:sub", "sub")):
            if re.search(want + r"(;|$)", css):
                look[key] = True
        if tag not in ("br", "img", "hr"):
            self.stack.append((tag, look))

    def handle_endtag(self, tag) -> None:
        while self.stack:
            if self.stack.pop()[0] == tag:
                break

    def handle_data(self, data) -> None:
        if data:
            self.runs.append({"t": data, **{k: v for _, look in self.stack for k, v in look.items()}})


def runs_of(text: str, html: str) -> list[dict]:
    p = _Runs()
    p.feed(html or "")
    p.close()
    if "".join(r["t"] for r in p.runs).strip() == text.strip() and p.runs:
        return p.runs
    return [{"t": text}]


def _hold(w: PdfWriter) -> list[dict]:
    out: list[dict] = []
    for n in range(1, len(w.pages) + 1):
        page = w.pages[n - 1]
        res = page.get("/Resources")
        xo = res.get_object().get("/XObject") if res is not None else None
        if xo is not None and any(str(k).startswith(items.PREFIX) for k in xo.get_object()):
            p = items.Page(w, n)
            for it in [v for _, v in p.items()] + items._merged(p.page, p.arr):
                if it.get("kind") == "text":
                    font = items._norm_font(it.get("font"))
                    out.append({"page": n, "x": float(it.get("x") or 0), "y": float(it.get("y") or 0), "p": p,
                                "item": {**it, "font": font, "paras": items._norm_paras(it.get("paras"), font)}})
        arr = page.get("/Annots")
        box = core.view_box(page) if arr is not None else None
        for ref in arr.get_object() if arr is not None else ():
            a = ref.get_object()
            if not isinstance(a, DictionaryObject) or KEY not in a:
                continue
            try:
                kept = json.loads(str(a[KEY]))
            except ValueError:
                continue
            mark = citemark.clean(kept.get("cite") if isinstance(kept, dict) else None)
            if mark:
                x0, y0, x1, y1 = (float(v) for v in a["/Rect"])
                out.append({"page": n, "x": min(x0, x1) - box[0], "y": box[3] - max(y0, y1), "annot": a, "mark": mark, "size": float(kept.get("size") or 11),
                            "color": str(kept.get("color") or "#111111"), "w": abs(x1 - x0), "h": abs(y1 - y0)})
    out.sort(key=lambda h: (h["page"], round(h["y"], 1), h["x"]))
    return out


def _groups(it: dict) -> list[dict]:
    out: list[dict] = []
    at = 0
    for pi, para in enumerate(it["paras"]):
        for ri, r in enumerate(para["runs"]):
            mark, t = r.get("cite"), r.get("t", "")
            last = out[-1] if out else None
            if mark and last and last["mark"] == mark and last["last"] == (pi, ri - 1):
                last.update(text=last["text"] + t, end=at + len(t), last=(pi, ri))
                last["runs"].append(r)
            elif mark:
                out.append({"mark": mark, "text": t, "start": at, "end": at + len(t), "first": (pi, ri), "last": (pi, ri), "runs": [r]})
            at += len(t)
        at += 1
    return out


def _story(held: dict, holders: list[dict]) -> list[tuple[dict, list[dict]]]:
    it = held["item"]
    if not it.get("thread"):
        return [(held, it["paras"])]
    frames = sorted((h for h in holders if "item" in h and h["item"].get("thread") == it["thread"]), key=lambda h: int(h["item"].get("seq") or 0))
    shares, _ = items.split_story(it["font"], it["paras"], [(h["item"]["w"], h["item"]["h"]) for h in frames])
    return list(zip(frames, shares))


def _lay(held: dict, paras: list[dict]) -> list[dict]:
    it = {**held["item"], "font": dict(held["item"]["font"]), "paras": paras}
    if it["font"].get("orig"):
        ref = items._form_font(held["p"].form_ref(it["id"]))
        if ref is None:
            it["font"].pop("orig")
        else:
            it["_fi"] = FontInfo(ref)
    fi, ob = it.get("_fi"), items._orig_style(it)
    line_h = it["font"]["size"] * it["font"]["lineHeight"]
    lines, _ = items.layout(it)
    out = []
    for ln in lines:
        x = ln["x"]
        for word in ln["words"]:
            for p in word:
                name, k = items._piece_font(p, it["font"]["family"], fi, ob)
                wide = items._piece_width(p, name, it["font"]["size"] * k, fi) + (ln["extra"] if p.get("space") else 0)
                if p.get("cite"):
                    last = out[-1] if out else None
                    if last and last["id"] == p["cite"]["id"] and last["y"] == ln["y"] and abs(last["x"] + last["w"] - x) < 0.01:
                        last["w"] += wide
                    else:
                        out.append({"id": p["cite"]["id"], "x": x, "y": ln["y"], "w": wide, "h": line_h, "used": False})
                x += wide
    return [{**r, **_place(it, r), "page": held["page"]} for r in out]


def _place(it: dict, r: dict) -> dict:
    a = math.radians(float(it.get("rot") or 0))
    cx, cy = it["x"] + it["w"] / 2, it["y"] + it["h"] / 2
    pts = []
    for px, py in ((r["x"], r["y"]), (r["x"] + r["w"], r["y"]), (r["x"], r["y"] + r["h"]), (r["x"] + r["w"], r["y"] + r["h"])):
        dx, dy = px - it["w"] / 2, py - it["h"] / 2
        dx, dy = -dx if it.get("flipH") else dx, -dy if it.get("flipV") else dy
        pts.append((cx + dx * math.cos(a) - dy * math.sin(a), cy + dx * math.sin(a) + dy * math.cos(a)))
    x0, y0 = min(p[0] for p in pts), min(p[1] for p in pts)
    return {"x": x0, "y": y0, "w": max(p[0] for p in pts) - x0, "h": max(p[1] for p in pts) - y0}


def _rects(held: dict, holders: list[dict], groups: list[dict]) -> list[list[dict]]:
    found = [r for h, paras in _story(held, holders) for r in _lay(h, paras)]
    out: list[list[dict]] = []
    for g in groups:
        out.append([])
        if g["mark"]["kind"] == "bib":
            out[-1] = [r for r in found if r["id"] == g["mark"]["id"]]
            continue
        for r in found:
            if r["used"] or r["id"] != g["mark"]["id"]:
                continue
            r["used"] = True
            out[-1].append(r)
            if sum(1 for x in groups if x["mark"]["id"] == g["mark"]["id"]) > 1:
                break
    return [[{k: round(r[k], 2) if k != "page" else r[k] for k in ("page", "x", "y", "w", "h")} for r in rs] for rs in out]


def _marked(r) -> bool:
    for page in r.pages:
        res = page.get("/Resources")
        xo = res.get_object().get("/XObject") if res is not None else None
        for name, ref in xo.get_object().items() if xo is not None else ():
            if str(name).startswith(items.PREFIX) and '"cite":{' in str(ref.get_object().get(items.KEY) or ""):
                return True
        arr = page.get("/Annots")
        if any(KEY in a for a in (x.get_object() for x in (arr.get_object() if arr is not None else ())) if isinstance(a, DictionaryObject)):
            return True
    return False


def spans(path, passwords: list[str] | None = None, rects: bool = True) -> list[dict]:
    r = core.reader(path, passwords)
    if not _marked(r):
        return []
    holders = _hold(PdfWriter(clone_from=r))
    out: list[dict] = []
    for h in holders:
        if "annot" in h:
            m = h["mark"]
            text = str(h["annot"].get("/Contents") or "")
            out.append({"id": m["id"], "kind": "citation", "page": h["page"], "comment": str(h["annot"].get("/NM") or ""), "item": None, "text": text, "start": 0, "end": len(text),
                        "ids": m["ids"], "locators": m.get("locators") or {}, "style": m["style"], "locale": m["locale"],
                        "rects": [{"page": h["page"], "x": round(h["x"], 2), "y": round(h["y"], 2), "w": round(h["w"], 2), "h": round(h["h"], 2)}]})
            continue
        groups = _groups(h["item"])
        boxes = _rects(h, holders, groups) if groups and rects else [[] for _ in groups]
        bibs: dict[str, dict] = {}
        for g, box in zip(groups, boxes):
            m = g["mark"]
            had = bibs.get(m["id"])
            if had is not None:
                had.update(end=g["end"], text=had["text"] + "\n" + g["text"], ids=had["ids"] + m["ids"])
                continue
            row = {"id": m["id"], "kind": "bibliography" if m["kind"] == "bib" else "citation", "page": h["page"], "comment": None, "item": h["item"]["id"],
                   "text": g["text"], "start": g["start"], "end": g["end"], "ids": list(m["ids"]), "locators": m.get("locators") or {},
                   "style": m["style"], "locale": m["locale"], "rects": box}
            out.append(row)
            if m["kind"] == "bib":
                bibs[m["id"]] = row
    return out


def look(rows: list[dict]) -> dict:
    last = rows[-1] if rows else {}
    return {"style": last.get("style") or "", "locale": last.get("locale") or "", "citations": sum(1 for r in rows if r["kind"] == "citation"),
            "bibliographies": sum(1 for r in rows if r["kind"] == "bibliography")}


def _ask(mark: dict) -> dict:
    return {"ids": mark["ids"], **({"locators": mark["locators"]} if mark.get("locators") else {})}


def _known(args: dict, rows: list[dict]) -> tuple[str, str]:
    now = look(rows)
    style, locale = str(args.get("style") or now["style"] or "apa"), str(args.get("locale") or args.get("lang") or now["locale"] or "en-US")
    if not citemark.STYLE.fullmatch(style):
        raise formcite.CiteError("style is a name FormCite lists, such as apa or ieee")
    if not citemark.LOCALE.fullmatch(locale):
        raise formcite.CiteError("locale is a code such as en-US or de-DE")
    return style, locale


def preview(path, ask: dict, passwords: list[str] | None = None) -> dict:
    rows = spans(path, passwords, rects=False) if path is not None else []
    style, locale = _known(ask, rows)
    mark = citemark.clean({"id": "c" + uuid.uuid4().hex[:10], "ids": ask.get("ids"), "locators": ask.get("locators"), "style": style, "locale": locale})
    if mark is None:
        raise ValueError("Choose at least one item to cite")
    cited = [r for r in rows if r["kind"] == "citation"]
    page, y = ask.get("page"), ask.get("y")
    at = len(cited)
    if isinstance(page, int):
        def before(r: dict) -> bool:
            return r["item"] == ask.get("item") if ask.get("item") and r["page"] == page else (r["page"], r["y"]) <= (page, y if isinstance(y, (int, float)) else 1e9)
        where = {h["item"]["id"]: h["y"] for h in _hold(PdfWriter(clone_from=core.reader(path, passwords))) if "item" in h}
        at = sum(1 for r in cited if before({**r, "y": where.get(r["item"], 0)}))
    asks = [_ask(r) for r in cited]
    asks.insert(at, _ask(mark))
    got = formcite.document(asks, style, locale)["citations"][at]
    return {"text": got["text"], "runs": [{**r, "cite": mark} for r in runs_of(got["text"], got.get("html") or "")], "style": style, "locale": locale}


def _bib_paras(entries: list[dict], mark: dict, like: dict) -> list[dict]:
    keep = {k: like["runs"][0][k] for k in ("color", "u", "s") if like["runs"][0].get(k)}
    shape = {k: like[k] for k in ("align", "list", "level", "hang", "start") if k in like}
    if not entries:
        return [{**shape, "runs": [{"t": " ", **keep, "cite": {**mark, "ids": []}}]}]
    return [{**shape, "dir": bidi.direction(e["text"]), "runs": [{**r, **keep, "cite": {**mark, "ids": [str(e["id"])]}} for r in runs_of(e["text"], e.get("html") or "")]} for e in entries]


def _renewed(it: dict, texts: list[dict], bibs: dict, style: str, locale: str) -> list[dict]:
    groups = _groups(it)
    firsts = {g["first"]: g for g in groups}
    inside = {(g["first"][0], r) for g in groups for r in range(g["first"][1], g["last"][1] + 1)}
    paras: list[dict] = []
    done: set[str] = set()
    for pi, para in enumerate(it["paras"]):
        runs: list[dict] = []
        dropped = False
        for ri, r in enumerate(para["runs"]):
            g = firsts.get((pi, ri))
            if g is None:
                if (pi, ri) not in inside:
                    runs.append(r)
                continue
            mark = {**g["mark"], "style": style, "locale": locale}
            if mark["kind"] == "bib":
                if mark["id"] not in done:
                    done.add(mark["id"])
                    if any(x.get("t", "").strip() for x in runs):
                        paras.append({**para, "runs": runs})
                    paras += _bib_paras(bibs[mark["id"]], mark, para)
                    runs = []
                dropped = True
                continue
            got = texts.pop(0)
            keep = {k: r[k] for k in ("color", "u", "s") if r.get(k)}
            for k in ("b", "i"):
                if all(x.get(k) for x in g["runs"]) and any(x.get(k) for x in para["runs"] if not x.get("cite")):
                    keep[k] = True
            runs += [{**x, **keep, "cite": mark} for x in runs_of(got["text"], got.get("html") or "")]
        if runs and (not dropped or any(x.get("t", "").strip() for x in runs)) or not para["runs"]:
            paras.append({**para, "runs": runs})
    return paras


def _comment_box(text: str, size: float, room: float) -> tuple[float, float]:
    from reportlab.pdfbase import pdfmetrics

    font = annot.font_for(text)
    wide = min(max(24.0, pdfmetrics.stringWidth(text, font, size) + 8), max(60.0, room))
    return wide, len(annot.wrap(text, font, size, wide - 4)) * size * 1.2 + 6


def _comment(src: Path, out: Path, req: dict, text: str, mark: dict, passwords, author: str) -> None:
    w = PdfWriter(clone_from=core.reader(src, passwords))
    x0, _, x1, _ = core.view_box(w.pages[req["page"] - 1])
    wide, high = _comment_box(text, req["size"], min(300.0, x1 - x0 - req["x"] - 12))
    annot.annotate(src, out, [{"kind": "freetext", "page": req["page"], "x": req["x"], "y": req["y"], "w": wide, "h": high, "text": text, "size": req["size"],
                               "color": req["color"], "flatten": False}], passwords=passwords, author=author)
    w = PdfWriter(clone_from=core.reader(out, passwords))
    a = w.pages[req["page"] - 1]["/Annots"].get_object()[-1].get_object()
    a[KEY] = TextStringObject(json.dumps({"cite": mark, "size": req["size"], "color": req["color"]}, separators=(",", ":")))
    with open(out, "wb") as fh:
        w.write(fh)


def _renew_comments(path: Path, jobs: list[tuple[str, dict, str, dict]], passwords, work: Path) -> None:
    for k, (nm, held, text, mark) in enumerate(jobs):
        tmp = work / f"note{k}.pdf"
        _comment(path, tmp, {"page": held["page"], "x": held["x"], "y": held["y"], "size": held["size"], "color": held["color"]}, text, mark, passwords, "")
        w = PdfWriter(clone_from=core.reader(tmp, passwords))
        arr = w.pages[held["page"] - 1]["/Annots"].get_object()
        fresh = arr[-1].get_object()
        old = next(a for a in (r.get_object() for r in arr[:-1]) if str(a.get("/NM") or "") == nm)
        for key in ("/AP", "/Contents", "/Rect", "/M", str(KEY)):
            old[NameObject(key)] = fresh.raw_get(key)
        old.pop(NameObject("/RC"), None)
        w.pages[held["page"] - 1][NameObject("/Annots")] = ArrayObject(list(arr)[:-1])
        with open(path, "wb") as fh:
            w.write(fh)


def _room(held: dict, paras: list[dict]) -> float | None:
    """The height left on the page when the text needs more than that, None when it fits."""
    it = held["item"]
    x0, y0, x1, y1 = core.view_box(held["p"].page)
    line = it["font"]["size"] * it["font"]["lineHeight"]
    room = max(line, (y1 - y0) - it["y"] - 36)
    return round(room, 3) if items.layout({**it, "paras": paras})[1] > room else None


def _continued(src: Path, work: Path, held: dict, room: float, passwords) -> Path:
    w = PdfWriter(clone_from=core.reader(src, passwords))
    x0, y0, x1, y1 = core.view_box(w.pages[held["page"] - 1])
    w.insert_blank_page(width=x1 - x0, height=y1 - y0, index=held["page"])
    paged, framed, joined = (work / f"{n}.pdf" for n in ("paged", "framed", "joined"))
    with open(paged, "wb") as fh:
        w.write(fh)
    it, edit = held["item"], actions.get("edit_items").run
    made = edit(paged, framed, args={"add": [{"kind": "text", "page": held["page"] + 1, "x": it["x"], "y": MARGIN, "w": it["w"], "h": round(y1 - y0 - MARGIN - 36, 3), "font": it["font"], "text": ""}],
                                     "update": [{"id": it["id"], "page": held["page"], "h": room}]}, passwords=passwords)["ids"]
    edit(framed, joined, args={"thread": [{"from": it["id"], "to": made[0], "grow": True}]}, passwords=passwords)
    return joined


def _refresh(src: Path, out: Path, args: dict, passwords) -> dict:
    w = PdfWriter(clone_from=core.reader(src, passwords))
    holders = _hold(w)
    n_pages = len(w.pages)
    marks = [m for h in holders for m in ([h["mark"]] if "annot" in h else [g["mark"] for g in _groups(h["item"])])]
    if not marks:
        raise ValueError(NOTHING)
    style, locale = _known(args, [{"kind": "", "style": m["style"], "locale": m["locale"]} for m in marks])
    cited = [_ask(m) for m in marks if m["kind"] == "cite"]
    got = formcite.document(cited, style, locale) if cited else {"citations": [], "bibliography": {"entries": []}}
    texts = list(got["citations"])
    bibs: dict[str, list[dict]] = {}
    for m in marks:
        if m["kind"] == "bib" and m["id"] not in bibs:
            own = list(dict.fromkeys(i for x in marks if x["id"] == m["id"] for i in x["ids"]))
            bibs[m["id"]] = formcite.bibliography(own, style, locale)["entries"] if m.get("only") and own else got["bibliography"]["entries"]
    updates, notes = [], []
    for h in holders:
        if "annot" in h:
            t = texts.pop(0)
            mark = {**h["mark"], "style": style, "locale": locale}
            if t["text"] != str(h["annot"].get("/Contents") or "") or mark != h["mark"]:
                notes.append((str(h["annot"].get("/NM") or ""), h, t["text"], mark))
            continue
        it = h["item"]
        groups = _groups(it)
        if not groups:
            continue
        paras = items._norm_paras(_renewed(it, texts, bibs, style, locale), it["font"])
        if paras != it["paras"]:
            room = _room(h, paras) if any(g["mark"]["kind"] == "bib" for g in groups) and not it.get("thread") else None
            if room is not None and h["y"] > LOW:
                with tempfile.TemporaryDirectory() as work:
                    return _refresh(_continued(src, Path(work), h, room, passwords), out, args, passwords)
            updates.append({"id": it["id"], "page": h["page"], "paras": paras, **({"grow": True, "h": room} if room is not None else {})})
    res = {"pages": n_pages, "changed": len(updates) + len(notes), "citations": len(cited), "bibliographies": len(bibs), "style": style, "locale": locale}
    if updates:
        done = actions.get("edit_items").run(src, out, args={"update": updates}, passwords=passwords)
        res["pages"] = done["pages"]
    else:
        shutil.copyfile(src, out)
    if notes:
        with tempfile.TemporaryDirectory() as work:
            _renew_comments(out, notes, passwords, Path(work))
    return res


def update(src, out, *, args: dict | None = None, pages=None, passwords: list[str] | None = None) -> dict:
    return _refresh(Path(src), Path(out), args or {}, passwords)


def _start(args: dict, n: int) -> tuple[int, float, float, float]:
    try:
        page = int(args.get("page") or 1)
        x, y, size = float(args.get("x", MARGIN)), float(args.get("y", MARGIN)), float(args.get("size") or 11)
    except (TypeError, ValueError):
        raise ValueError("page, x, y and size are numbers; x and y are points from the top left of the page") from None
    if not 1 <= page <= n:
        raise ValueError(f"Page {page} is out of range (1 to {n})")
    return page, x, y, max(4.0, min(144.0, size))


def _font(args: dict, size: float) -> dict:
    font = args.get("font")
    base = dict(font) if isinstance(font, dict) else {"family": font} if isinstance(font, str) else {}
    return {"family": "serif", "size": size, "color": str(args.get("color") or "#111111"), "lineHeight": 1.25, **base}


def insert(src, out, *, args: dict | None = None, pages=None, passwords: list[str] | None = None) -> dict:
    from app.core import config

    args = args or {}
    rows = spans(src, passwords, rects=False)
    style, locale = _known(args, rows)
    raw = args.get("ids") if isinstance(args.get("ids"), list) else [args["ids"]] if args.get("ids") else []
    mark = citemark.clean({"id": "c" + uuid.uuid4().hex[:10], "ids": raw, "locators": args.get("locators"), "style": style, "locale": locale})
    if mark is None:
        raise ValueError("insert_citation needs ids: the FormCite items to cite; cite_search finds them")
    page, x, y, size = _start(args, core.page_count(src, passwords))
    with tempfile.TemporaryDirectory() as work:
        mid = Path(work) / "mid.pdf"
        if args.get("placement") == "comment":
            _comment(Path(src), mid, {"page": page, "x": x, "y": y, "size": size, "color": str(args.get("color") or "#111111")}, "…", mark, passwords,
                     str(config.read_settings().get("author") or ""))
            made = []
        else:
            x0, _, x1, _ = core.view_box(core.reader(src, passwords).pages[page - 1])
            wide = float(args.get("w") or max(40.0, min(240.0, x1 - x0 - x - 18)))
            made = actions.get("edit_items").run(src, mid, args={"add": [{"kind": "text", "page": page, "x": x, "y": y, "w": wide, "font": _font(args, size),
                                                                         "paras": [{"runs": [{"t": "…", "cite": mark}]}]}]}, passwords=passwords)["ids"]
        res = _refresh(mid, Path(out), {"style": style, "locale": locale}, passwords)
    return {**res, "ids": made, "cite": mark["id"], "added": 1}


def bibliography(src, out, *, args: dict | None = None, pages=None, passwords: list[str] | None = None) -> dict:
    args = args or {}
    rows = spans(src, passwords, rects=False)
    style, locale = _known(args, rows)
    own = [str(i) for i in args.get("ids") or []] if isinstance(args.get("ids"), list) else []
    if not own and not any(r["kind"] == "citation" for r in rows):
        raise ValueError(NOTHING)
    marks = [m for m in (citemark.clean({"id": "b" + uuid.uuid4().hex[:10], "kind": "bib", "ids": own, "style": style, "locale": locale, "only": bool(own)}),) if m]
    w = PdfWriter(clone_from=core.reader(src, passwords))
    page, x, y, size = _start({**args, "page": 1} if args.get("new_page") else args, len(w.pages))
    with tempfile.TemporaryDirectory() as work:
        base = Path(src)
        x0, _, x1, _ = core.view_box(w.pages[page - 1])
        if args.get("new_page"):
            last = w.pages[-1]
            a0, b0, a1, b1 = core.view_box(last)
            wide, high = (b1 - b0, a1 - a0) if core.rotation(last) % 180 else (a1 - a0, b1 - b0)
            w.add_blank_page(width=wide, height=high)
            base = Path(work) / "page.pdf"
            with open(base, "wb") as fh:
                w.write(fh)
            page, x, y, x0, x1 = len(w.pages), MARGIN, MARGIN, 0.0, wide
        title = str(args.get("title") or "").strip()[:200]
        paras = [*([{"runs": [{"t": title, "b": True}]}] if title else []), {"runs": [{"t": "…", "cite": marks[0]}]}]
        mid = Path(work) / "mid.pdf"
        room = float(args.get("w") or max(80.0, x1 - x0 - x - (MARGIN if args.get("new_page") else 36.0)))
        made = actions.get("edit_items").run(base, mid, args={"add": [{"kind": "text", "page": page, "x": x, "y": y, "w": room, "font": _font(args, size), "paras": paras}]},
                                             passwords=passwords)["ids"]
        res = _refresh(mid, Path(out), {"style": style, "locale": locale}, passwords)
    return {**res, "ids": made, "cite": marks[0]["id"], "page": page, "added": 1}


def read(path, *, args: dict | None = None, pages=None, passwords: list[str] | None = None):
    rows = spans(path, passwords)
    if pages or (args or {}).get("pages"):
        want = set(core.parse_pages(pages or (args or {}).get("pages"), core.page_count(path, passwords)))
        rows = [r for r in rows if r["page"] in want]
    lines = [f"p{r['page']} {r['kind']} {r['id']} · {r['style']} {r['locale']} · {', '.join(r['ids'])} · {r['text'][:200]}" for r in rows]
    return "\n".join(lines) or f"{NOTHING}.", {"spans": rows, **look(rows)}


def search(path, *, args: dict | None = None, pages=None, passwords: list[str] | None = None):
    args = args or {}
    try:
        limit = max(1, min(50, int(args.get("limit") or 15)))
    except (TypeError, ValueError):
        limit = 15
    rows = formcite.search(str(args.get("query") or ""), limit)
    lines = [f"{r['id']} · {r.get('title') or 'Untitled'} · {r.get('creators') or ''} · {r.get('year') or ''} · {r.get('container_title') or ''}" for r in rows]
    return "\n".join(lines) or "No item in the FormCite library matches.", {"items": rows}


STYLE = actions.Field("style", "Citation style", hint="apa, ieee or any style FormCite lists")
LOCALE = actions.Field("locale", "Language", hint="en-US, de-DE and so on")
actions.register(actions.Action("citations", "read", "List citations", words=("references", "bibliography", "cited sources"), fields=(actions.PAGES,), run=read))
actions.register(actions.Action("cite_search", "read", "Search the FormCite library", words=("references", "sources", "find a source"), fields=(actions.Field("query", "Words"),), run=search))
actions.register(actions.Action("insert_citation", "change", "Insert citation", "cited", ("cite", "reference", "source"), fields=(STYLE, LOCALE), run=insert))
actions.register(actions.Action("insert_bibliography", "change", "Insert bibliography", "bibliography", ("references", "works cited", "reference list"), fields=(STYLE, LOCALE), run=bibliography))
actions.register(actions.Action("update_citations", "change", "Update citations", "citations", ("citation style", "reformat bibliography", "renumber"), fields=(STYLE, LOCALE), run=update))
