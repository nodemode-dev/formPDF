import io
import math
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from pypdf import PdfWriter
from pypdf.generic import ArrayObject, DictionaryObject, NameObject, TextStringObject

from app.services.pdf import actions, bidi, core, fontkit, items, outline, textedit
from app.services.pdf.content import interp
from app.services.pdf.content.fonts import FontInfo

from . import fonts, lib, segments
from .area import Area
from .flow import Flow, reading_order

SHRINK = 0.8
LOWEST = 0.5
STEP = 0.02
UNSPACED = ("ja", "zh")
MOVED = "This PDF is not the one this project was made from any more. Make the project again; what is translated is kept."


@dataclass
class Sheet:
    """One page being rebuilt: what was found on it, and the item each translated paragraph became."""
    n: int
    pg: items.Page
    scan: bool
    found: dict[str, dict]
    area: Area
    fonts: list
    made: dict[str, dict] = field(default_factory=dict)


@dataclass
class Spot:
    sheet: Sheet
    was: dict
    item: dict
    room: float


@dataclass
class Work:
    para: dict
    runs: list[dict]
    spots: list[Spot] = field(default_factory=list)
    shares: list[list[dict]] = field(default_factory=list)
    scale: float = 1.0
    spacing: float = 1.2
    fits: bool = True


def _runs(p: dict, para: dict, by: dict) -> tuple[list[dict], bool]:
    """The runs of a translated paragraph and whether anything in it was translated; a sentence with no translation keeps its own words."""
    out: list[dict] = []
    some = False
    joined = lib.base(p["tgt"]) in UNSPACED
    base = tuple(para["base"])
    for sid in para["segments"]:
        s = by[sid]
        target = s["target"].strip()
        some = some or bool(target)
        if out and not (joined and target):
            out[-1]["t"] += " "
        for r in segments.uncoded(target or s["source"], s.get("codes") or {}, base, s.get("look")):
            style = {k: v for k, v in r.items() if k != "t"}
            if out and {k: v for k, v in out[-1].items() if k != "t"} == style:
                out[-1]["t"] += r["t"]
            else:
                out.append(dict(r))
    return out, some


def _sheet(w: PdfWriter, n: int) -> Sheet:
    segments.open_layer(w, w.pages[n - 1])
    pg = items.Page(w, n)
    ops, _ = pg.base_ops()
    run = interp.Interpreter(w, forms=False)
    run.run(ops, pg.res, interp.IDENTITY, (), 0, set())
    flow = Flow()
    listed = textedit.detect(pg.page, w, run.out, flow)
    reading_order(listed)
    found = {q["key"]: q for q in listed}
    added = [v for _, v in pg.items() if v.get("kind") == "text"]
    side, _, _, top = core.view_box(pg.page)
    for q in found.values():
        if q.get("_column"):
            q["_column"] = (q["_column"][0] - side, q["_column"][1] - side)
        q["_base"] = top - q["_p"][0].v
        q["_glyphs"] = q["_p"] = None
    return Sheet(n, pg, flow.scan, found, Area(pg.page, list(found.values()), run.out.draws, added), list(run.out.fonts.values()))


def _para(para: dict, was: dict, runs: list[dict], rtl: bool, was_rtl: bool) -> dict:
    align = was.get("align", "left")
    if rtl != was_rtl and align in ("left", "right"):
        align = "right" if align == "left" else "left"
    out = {"align": align, "list": was.get("list", "none"), "level": was.get("level", 0), "dir": "rtl" if rtl else "ltr",
           "runs": runs, **({"hang": was["hang"]} if was.get("hang") else {}), **({"first": para["first"]} if para.get("first") else {})}
    if para.get("number") is not None and any(para["base"][:2]):
        lead = {"t": f"{para['number']}. ", **segments._style(tuple(para["base"]))}
        out["runs"] = [lead, *runs]
    elif para.get("number") is not None:
        out.update(list="number", start=para["number"], hang=max(para.get("hang") or 1.6, 0.62 * len(str(para["number"])) + 0.75))
    return out


def _worn(runs: list[dict], family: str) -> list[dict]:
    """Without the bold or italic an installed family cannot draw these letters in: a plain letter reads better than an empty box."""
    if not family.startswith(fontkit.SYS):
        return runs
    out = []
    for r in runs:
        want = (bool(r.get("b")), bool(r.get("i")))
        give = next((s for s in (want, (want[0], False), (False, False)) if fonts.draws(r["t"], family, *s)), (False, False))
        out.append({**{k: v for k, v in r.items() if k not in ("b", "i")}, **({"b": True} if give[0] else {}), **({"i": True} if give[1] else {})})
    return out


def _own(sheet: Sheet, it: dict):
    ref = items._form_font(sheet.pg.form_ref(it["id"])) if it["font"].get("orig") else None
    return FontInfo(ref) if ref is not None else None


def _broken(paras: list[dict], font: dict, wide: float, fi) -> bool:
    """Whether a word is wider than its frame at this size, so it would be cut in the middle."""
    ob = items._orig_style({"font": font, "_fi": fi})
    for q in paras:
        avail = wide - (font["size"] * float(q.get("hang", 1.6)) if q.get("list", "none") != "none" else 0)
        if any(items._width(word, font["family"], font["size"], fi, ob) > avail + 0.01 for word in items._layout_runs(q, font) if not word[0].get("space")):
            return True
    return False


def _try(work: Work, k: float, spacing: float) -> list[list[dict]] | None:
    """The text of each frame when all of it fits at this scale and line spacing, else nothing."""
    first = work.spots[0]
    fi = _own(first.sheet, first.item)
    font = {**first.item["font"], "size": max(4.0, first.item["font"]["size"] * k), "lineHeight": spacing}
    paras = first.item["paras"]
    if any(_broken(paras, font, s.item["w"], fi) for s in work.spots):
        return None
    if len(work.spots) == 1:
        _, h = items.layout({**first.item, "font": font, "_fi": fi})
        return [paras] if h <= first.room + 0.3 else None
    shares, over = items.split_story(font, paras, [(s.item["w"], s.room + 0.3) for s in work.spots], fi)
    return None if over else shares


def _fit(work: Work, limit: float) -> None:
    lh = work.spots[0].item["font"]["lineHeight"]
    tight = max(min(lh, 1.12), lh * 0.92)
    k = 1.0
    while True:
        for spacing in (lh, tight):
            got = _try(work, k, spacing)
            if got is not None:
                work.scale, work.spacing, work.shares = k, spacing, got
                return
        if k <= limit + 1e-6:
            break
        k = max(limit, round(k - STEP, 4))
    work.scale, work.spacing, work.fits = k, tight, False
    first = work.spots[0]
    if len(work.spots) == 1:
        work.shares = [first.item["paras"]]
        return
    font = {**first.item["font"], "size": max(4.0, first.item["font"]["size"] * k), "lineHeight": tight}
    frames = [(s.item["w"], s.room + 0.3) for s in work.spots[:-1]] + [(work.spots[-1].item["w"], 1e6)]
    work.shares, _ = items.split_story(font, first.item["paras"], frames, _own(first.sheet, first.item))


def _even(works: list[Work]) -> None:
    """Paragraphs of one size on one page shrink together, to what the tightest of them needs, so the page stays even."""
    least: dict[tuple, float] = {}

    def group(w: Work) -> tuple:
        first = w.spots[0]
        return first.sheet.n, round(first.item["font"]["size"], 1), first.was.get("_lines", 1) > 1

    for w in works:
        if w.fits:
            least[group(w)] = min(least.get(group(w), 1.0), w.scale)
    for w in works:
        same = least.get(group(w), w.scale)
        if not w.fits or same >= w.scale - 1e-6:
            continue
        for spacing in (w.spots[0].item["font"]["lineHeight"], w.spacing):
            got = _try(w, same, spacing)
            if got is not None:
                w.scale, w.spacing, w.shares = same, spacing, got
                break


def _turned(sheet: Sheet, it: dict, was: dict, at: int) -> None:
    pg = sheet.pg
    pg.write(it, at=at)
    a = math.radians(was["rot"])
    dw, dh = it["w"] - was["w"], it["h"] - was["h"]
    cx = was["x"] + was["w"] / 2 + dw / 2 * math.cos(a) - dh / 2 * math.sin(a)
    cy = was["y"] + was["h"] / 2 + dw / 2 * math.sin(a) + dh / 2 * math.cos(a)
    it.update(x=round(cx - it["w"] / 2, 3), y=round(cy - it["h"] / 2, 3))
    pg.write(it, at=at, form=pg.form_ref(it["id"]))


def _paper(path: Path, page: int, box: tuple, passwords) -> bytes:
    """One pixel of the colour behind a recognised paragraph of a scan, to cover the words in the picture with."""
    from PIL import Image

    from app.services import pdf as pdfsvc

    img = Image.open(io.BytesIO(pdfsvc.render_png(path, page, 1.0, passwords))).convert("RGB")
    a, b, c, d = (int(v) for v in box)
    part = img.crop((max(0, a - 3), max(0, b - 3), min(img.width, c + 3), min(img.height, d + 3)))
    count = part.quantize(8).convert("RGB").getcolors(part.width * part.height) or [(1, (255, 255, 255))]
    buf = io.BytesIO()
    Image.new("RGB", (1, 1), max(count)[1]).save(buf, "PNG")
    return buf.getvalue()


def _cover(sheet: Sheet, path, was: dict, passwords) -> None:
    pad = 0.15 * was["font"]["size"]
    box = (was["x"], was["y"], was["x"] + was["w"], was["y"] + was["h"])
    img, iw, ih, orient, fmt = items.image_object(sheet.pg.w, _paper(path, sheet.n, box, passwords))
    sheet.pg.write({"v": 1, "id": items._new_id(), "kind": "picture", "page": sheet.n, "rot": was["rot"], "x": round(box[0] - pad, 3), "y": round(box[1] - pad, 3),
                    "w": round(was["w"] + 2 * pad, 3), "h": round(was["h"] + 2 * pad, 3), "crop": {"l": 0.0, "t": 0.0, "r": 0.0, "b": 0.0},
                    "iw": iw, "ih": ih, "orient": orient, "format": fmt, "_image": img})


def _place(work: Work) -> dict:
    size = work.spots[0].item["font"]["size"]
    used = round(max(4.0, size * work.scale), 2)
    over = 0.0
    for spot, share in zip(work.spots, work.shares):
        pg, it, was = spot.sheet.pg, spot.item, spot.was
        at, _ = pg.find(it["id"])
        if not share:
            pg.remove(it["id"])
            continue
        own = _own(spot.sheet, it)
        it["font"] = {**it["font"], "size": used, "lineHeight": work.spacing}
        it.update(paras=share, auto=True)
        if spot.sheet.scan:
            del pg.arr[at]
            at = None
        if abs(was["rot"]) <= 1:
            it["y"] = round(was["_base"] - items.baseline({"font": it["font"], "_fi": own}), 3)
            pg.write(it, at=at)
        else:
            _turned(spot.sheet, it, was, at if at is not None else len(pg.arr))
        over = max(over, it["h"] - spot.room)
    first = work.spots[0]
    said = {"page": first.sheet.n, "segments": work.para["segments"], "text": "".join(r["t"] for r in work.runs)[:160], "size": size, "used": used}
    if work.fits:
        return {**said, "fits": True}
    return {**said, "fits": False, "over": round(max(0.0, over), 1), "box": [first.was[k] for k in ("x", "y", "w", "h")]}


def _items(sheet: Sheet, rows: list[tuple[dict, list[dict]]], limit: float, rtl: bool, was_rtl: bool, draw_with, stories: list[dict]) -> list[dict]:
    """Text formpdf added to the page itself: each text box keeps its place and is written again with its translation.
    The text of linked boxes is left in stories, to be divided between them once the copy is written."""
    per: dict[str, dict[int, tuple[dict, list[dict]]]] = defaultdict(dict)
    for para, runs in rows:
        _, iid, k = para["key"].split(":")
        per[iid][int(k)] = (para, runs)
    said = []
    for iid, paras in per.items():
        at, held = sheet.pg.find(iid)
        was = items._shown(held)
        font = {k: v for k, v in was["font"].items() if k != "orig"}
        font["family"] = draw_with(font["family"])
        it = {**held, "font": font, "auto": not held.get("thread")}
        it.pop("fit", None)
        it["paras"] = items._norm_paras([_para(paras[k][0], q, _worn(paras[k][1], font["family"]), rtl, was_rtl) if k in paras else q for k, q in enumerate(was["paras"])], font)
        if held.get("thread"):
            stories.append({"id": iid, "page": sheet.n, "paras": it["paras"], "font": font, "thread": held["thread"],
                            "segments": [s for v in paras.values() for s in v[0]["segments"]], "text": items._plain(it)[:160], "box": [it[k] for k in ("x", "y", "w", "h")]})
            continue
        q = {"key": f"item:{iid}", "x": it["x"], "y": it["y"], "w": it["w"], "h": it["h"], "rot": it.get("rot", 0.0), "font": font}
        room = max(it["h"], sheet.area.floor(q, it["x"], it["x"] + it["w"]) - it["y"]) if abs(q["rot"]) <= 1 else it["h"]
        work = Work(paras[min(paras)][0], [], [Spot(sheet, q, it, room)])
        _fit(work, limit)
        size = font["size"]
        it["font"] = {**font, "size": round(max(4.0, size * work.scale), 2), "lineHeight": work.spacing}
        sheet.pg.write(it, at=at)
        said.append({"page": sheet.n, "segments": [s for v in paras.values() for s in v[0]["segments"]], "text": items._plain(it)[:160], "size": size,
                     "used": it["font"]["size"], "fits": work.fits,
                     **({} if work.fits else {"over": round(max(0.0, it["h"] - room), 1), "box": [q[k] for k in ("x", "y", "w", "h")]})})
    return said


def _tell(out: Path, stories: list[dict]) -> list[dict]:
    """Divides each translated story between its linked boxes, which takes or gives back pages where the boxes grow."""
    made = out.with_name(out.name + ".story")
    try:
        actions.get("edit_items").run(out, made, args={"update": [{k: s[k] for k in ("id", "page", "paras", "font")} for s in stories]})
        made.replace(out)
    finally:
        made.unlink(missing_ok=True)
    over = {v.get("thread") for v in items.read(out, args={"items_only": True})[1]["items"] if v.get("overflow")}
    return [{"page": s["page"], "segments": s["segments"], "text": s["text"], "size": s["font"]["size"], "used": s["font"]["size"], "fits": s["thread"] not in over,
                            **({"over": 0.0, "box": s["box"]} if s["thread"] in over else {})} for s in stories]


def _recite(out: Path, tgt: str) -> list[dict]:
    """The citations and the bibliography of the copy in the language it is now in, when FormCite can be asked."""
    from app.services import formcite
    from app.services.pdf import cites

    if not cites.spans(out, rects=False):
        return []
    made = out.with_name(out.name + ".cited")
    try:
        got, base = formcite.styles(), lib.base(tgt)
        known = {x.lower(): x for x in [*got["locales"], got["locale"]]}
        near = [x for x in (got["locale"], *got["locales"]) if lib.base(x) == base]
        locale = known.get(tgt.lower()) or known.get(f"{base}-{base}") or (near[0] if near else tgt)
        cites.update(out, made, args={"locale": locale})
        made.replace(out)
    except ValueError as err:
        return [{"page": 1, "kind": "citations", "text": f"The citations and the bibliography are still in the language they had. {err}"}]
    finally:
        made.unlink(missing_ok=True)
    return []


def _unsign(w: PdfWriter) -> int:
    root = w._root_object
    root.pop("/Perms", None)
    form = root.get("/AcroForm")
    if form is None:
        return 0
    form = form.get_object()
    gone: set[int] = set()
    count = 0

    def keep(ref) -> bool:
        nonlocal count
        f = ref.get_object()
        kids = f.get("/Kids")
        kids = kids.get_object() if kids is not None else None
        if f.get("/FT") == "/Sig" and f.get("/V") is not None:
            count += 1
            gone.add(id(f))
            gone.update(id(k.get_object()) for k in kids or [])
            return False
        if kids is not None:
            f[NameObject("/Kids")] = ArrayObject(k for k in kids if "/T" not in k.get_object() or keep(k))
        return True

    fields = form.get("/Fields")
    form[NameObject("/Fields")] = ArrayObject(r for r in (fields.get_object() if fields is not None else []) if keep(r))
    if not count:
        return 0
    form.pop("/SigFlags", None)
    for page in w.pages:
        ann = page.get("/Annots")
        if ann is not None:
            page[NameObject("/Annots")] = ArrayObject(a for a in ann.get_object() if id(a.get_object()) not in gone)
    return count


def _titles(w: PdfWriter, p: dict, by: dict) -> int:
    if "/Outlines" not in w._root_object:
        return 0
    norm = lib.part("memory").normalise
    said: dict[str, str] = {}
    for para in p["paras"]:
        segs = [by[s] for s in para["segments"]]
        if all(s["target"].strip() for s in segs):
            lead = f"{para['number']}. " if para.get("number") is not None else ""
            was, now = (segments.CODE.sub("", " ".join(s[k] for s in segs)) for k in ("source", "target"))
            said[norm(lead + was)] = said[norm(was)] = lead + now
    n = 0
    for ref, _ in outline._listed(outline._root(w)):
        new = said.get(norm(str(ref.get_object().get("/Title", ""))))
        if new:
            ref.get_object()[NameObject("/Title")] = TextStringObject(new)
            n += 1
    return n


def _retag(out: Path) -> None:
    from app.services.pdf import access

    made = out.with_name(out.name + ".tagged")
    try:
        access.tag(out, made, args={})
        made.replace(out)
    except Exception:
        made.unlink(missing_ok=True)


def build(p: dict, path: Path, out: Path, *, passwords: list[str] | None = None, shrink: float = SHRINK, progress=None, cancelled=lambda: False) -> dict:
    why = fonts.ready(p["tgt"])
    if why:
        raise ValueError(why)
    limit = max(LOWEST, min(1.0, float(shrink)))
    by, kept = {}, []
    for s in p["segments"]:
        target, back = segments.with_content(s["target"], s.get("codes") or {})
        by[s["id"]] = {**s, "target": target}
        kept += [{"page": s["page"], "segments": [s["id"]], "text": text} for text in back]
    rtl, was_rtl = lib.is_rtl(p["tgt"]), lib.is_rtl(p["src"])
    works: list[Work] = []
    boxes: dict[int, list[tuple[dict, list[dict]]]] = defaultdict(list)
    for para in p["paras"]:
        runs, some = _runs(p, para, by)
        if some and para["key"].startswith("item:"):
            boxes[para["page"]].append((para, runs))
        elif some:
            works.append(Work(para, runs))
    if not works and not boxes:
        raise ValueError("Nothing is translated yet, so there is no copy to make.")
    everything = "".join(r["t"] for runs in [w.runs for w in works] + [runs for rows in boxes.values() for _, runs in rows] for r in runs)
    bold = any(r.get("b") for runs in [w.runs for w in works] + [runs for rows in boxes.values() for _, runs in rows] for r in runs)
    family: dict[str, str] = {}

    def draw_with(kind: str) -> str:
        base = kind if kind in fontkit.FAMILIES else "sans"
        if base not in family:
            family[base] = fonts.choose(base, p["tgt"], everything)
            if family[base] != base:
                fontkit.font_name(family[base], text=everything)
                if bold and fonts.draws(everything, family[base], True, False):
                    fontkit.font_name(family[base], True, text=everything)
        return family[base] if family[base] != base else kind

    w = PdfWriter(clone_from=core.reader(path, passwords))
    signatures = _unsign(w)
    pages = sorted({f["page"] for x in works for f in x.para["frames"]} | set(boxes))
    if pages and pages[-1] > len(w.pages):
        raise ValueError(MOVED)
    steps, at = 3 * len(pages), 0

    def step() -> None:
        nonlocal at
        if cancelled():
            raise InterruptedError
        at += 1
        if progress:
            progress(at, steps)

    sheets: dict[int, Sheet] = {}
    for n in pages:
        sheets[n] = _sheet(w, n)
        step()
    texts: dict[str, str] = defaultdict(str)
    keys: dict[int, list[str]] = defaultdict(list)
    for x in works:
        for f in x.para["frames"]:
            if f["key"] not in sheets[f["page"]].found:
                raise ValueError(MOVED)
            keys[f["page"]].append(f["key"])
        texts[sheets[x.para["page"]].found[x.para["key"]]["fontName"]] += "".join(r["t"] for r in x.runs)
    keep = {name: not rtl and not bidi._NEEDS.search(text) for name, text in texts.items()}
    for n, sheet in sheets.items():
        for key in keys[n]:
            q = sheet.found[key]
            name = q["fontName"]
            if keep.get(name):
                info = next((f for f in sheet.fonts if f.key == q["_font"]), None)
                keep[name] = not sheet.scan and bool(q["font"].get("orig")) and textedit._usable(info, texts[name])
    for n, sheet in sheets.items():
        if keys[n]:
            sheet.made, _ = textedit.convert_many(sheet.pg, keys[n], Flow())
    for x in works:
        for f in x.para["frames"]:
            sheet = sheets[f["page"]]
            q = sheet.found[f["key"]]
            it = dict(sheet.pg.find(sheet.made[f["key"]]["id"])[1])
            font = dict(it["font"])
            if sheet.scan:
                font["color"] = "#111111"
            if not keep.get(q["fontName"]):
                font.pop("orig", None)
                font["family"] = draw_with(font["family"])
            it["font"] = font
            fullest = max((sheets[g["page"]].found[g["key"]] for g in x.para["frames"]), key=lambda v: v["_lines"])
            align = sheet.area.align(q, fullest["paras"][0]["align"], fullest["_lines"])
            it["paras"] = items._norm_paras([_para(x.para, {**q["paras"][0], "align": align}, _worn(x.runs, font["family"]), rtl, was_rtl)], font)
            left, wide = sheet.area.frame(q, align, q["_lines"])
            it.update(x=round(left, 3), w=round(wide, 3))
            it.pop("fit", None)
            room = sheet.area.floor(q, left, left + wide) - q["y"] if abs(q["rot"]) <= 1 else q["h"]
            x.spots.append(Spot(sheet, q, it, room))
    for n in pages:
        for x in works:
            if x.para["page"] == n:
                _fit(x, limit)
        step()
    _even(works)
    for sheet in sheets.values():
        for key in keys[sheet.n] if sheet.scan else ():
            _cover(sheet, path, sheet.found[key], passwords)
    said: list[dict] = []
    stories: list[dict] = []
    for n in pages:
        said += [_place(x) for x in works if x.para["page"] == n]
        if boxes.get(n):
            said += _items(sheets[n], boxes[n], limit, rtl, was_rtl, draw_with, stories)
        step()
    titles = _titles(w, p, by)
    root = w._root_object
    root[NameObject("/Lang")] = TextStringObject(p["tgt"])
    if rtl != was_rtl:
        prefs = root.get("/ViewerPreferences")
        prefs = DictionaryObject(prefs.get_object()) if prefs is not None else DictionaryObject()
        prefs[NameObject("/Direction")] = NameObject("/R2L" if rtl else "/L2R")
        root[NameObject("/ViewerPreferences")] = prefs
    tagged = "/StructTreeRoot" in root
    if tagged:
        from app.services.pdf import access

        access._untag(w)
    try:
        w.compress_identical_objects(remove_identicals=False, remove_orphans=True)
    except Exception:
        pass
    with open(out, "wb") as fh:
        w.write(fh)
    if stories:
        said += _tell(out, stories)
    cited = _recite(out, p["tgt"])
    if tagged:
        _retag(out)
    columns = sorted(n for n, s in sheets.items() if len({q["_column"] for q in s.found.values() if q.get("_column")}) > 1) if rtl != was_rtl else []
    turned = [{"page": n, "kind": "columns", "text": "The columns stay where they were, so check the order they are read in now that the text runs the other way."} for n in columns]
    misfits = [{k: v for k, v in s.items() if k != "fits"} for s in said if not s["fits"]]
    used = sorted({v[len(fontkit.SYS):] if v.startswith(fontkit.SYS) else fontkit.FAMILIES[v][1] for v in family.values()})
    return {"pages": core.page_count(out), "paragraphs": len(said), "shrink": limit, "misfits": misfits, "misfitPages": sorted({m["page"] for m in misfits}),
            "smaller": [{k: v for k, v in s.items() if k != "fits"} for s in said if s["fits"] and s["used"] < s["size"] - 0.01],
            "untranslated": [s["id"] for s in p["segments"] if not s["target"].strip()], "kept": kept, "bookmarks": titles, "signaturesLeftOut": signatures,
            "fonts": used, "missing": fonts.lacking(everything, next(iter(family.values()), "sans"))[:80], "notes": [*(p.get("notes") or []), *turned, *cited]}
