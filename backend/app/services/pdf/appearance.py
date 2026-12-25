import io
import re
import unicodedata

from pypdf import PdfReader, PdfWriter
from pypdf.generic import ArrayObject, DecodedStreamObject, DictionaryObject, FloatObject, NameObject
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfgen import canvas as rlcanvas

from . import annot, core, fontkit

MULTILINE, PASSWORD, COMBO, COMB = 1 << 12, 1 << 13, 1 << 17, 1 << 24


def _obj(v):
    return v.get_object() if hasattr(v, "get_object") else v


def _inherit(node, key):
    while node is not None:
        node = node.get_object()
        if key in node:
            return _obj(node[key])
        node = node.get("/Parent")
    return None


def _choices(widget) -> list[tuple[str, str]]:
    out = []
    for o in _inherit(widget, "/Opt") or []:
        o = _obj(o)
        if isinstance(o, list) and len(o) > 1:
            out.append((str(_obj(o[0])), str(_obj(o[1]))))
        else:
            out.append((str(o), str(o)))
    return out


def _values(widget) -> list[str]:
    v = _inherit(widget, "/V")
    if v is None:
        return []
    return [str(_obj(x)) for x in v] if isinstance(v, list) else [str(v)]


def _western(text: str) -> bool:
    try:
        text.encode("cp1252")
        return True
    except UnicodeEncodeError:
        return False


def needs(widget) -> bool:
    """Whether the stock drawing of a text or choice field would show something else than the screen does."""
    kind = _inherit(widget, "/FT")
    values = _values(widget)
    flags = int(_inherit(widget, "/Ff") or 0)
    if kind == "/Ch":
        choices = _choices(widget)
        names = dict(choices)
        if not flags & COMBO:
            values = [n for _, n in choices]
        elif any(names.get(v, v) != v for v in values):
            return True
    elif kind != "/Tx":
        return False
    elif flags & MULTILINE and any(values):
        return True
    return not all(_western(v.replace("\n", " ").replace("\r", " ")) for v in values)


def _font(text: str, family: str) -> str:
    fam, name = fontkit.pick(text, family)
    if fontkit.covers(text, fam):
        return name
    for other in fontkit.system_families():
        try:
            if fontkit.covers(text, fontkit.SYS + other):
                return fontkit.font_name(fontkit.SYS + other, text=text)
        except Exception:
            continue
    if any("\uac00" <= ch <= "\ud7a3" for ch in text):
        cid = "HYGothic-Medium"
    elif any("\u3040" <= ch <= "\u30ff" for ch in text):
        cid = "HeiseiKakuGo-W5"
    elif any("\u4e00" <= ch <= "\u9fff" for ch in text):
        cid = "STSong-Light"
    else:
        return name
    pdfmetrics.registerFont(UnicodeCIDFont(cid))
    return cid


def _style(da: str) -> tuple[str, float, tuple[float, ...]]:
    font = re.search(r"/(\S+)\s+([\d.]+)\s+Tf", da)
    face, size = (font.group(1), float(font.group(2))) if font else ("Helv", 0.0)
    family = "mono" if face.startswith("Cour") else "serif" if face.startswith("Ti") else "sans"
    color: tuple[float, ...] = (0.0,)
    found = re.search(r"((?:[\d.]+\s+){1,4})(g|rg|k)(?![A-Za-z])", da)
    if found:
        color = tuple(float(x) for x in found.group(1).split())
    return family, size, color


def _ink(c, color, stroke: bool = False) -> None:
    if len(color) == 1:
        (c.setStrokeGray if stroke else c.setFillGray)(color[0])
    elif len(color) == 3:
        (c.setStrokeColorRGB if stroke else c.setFillColorRGB)(*color)
    elif len(color) == 4:
        (c.setStrokeColorCMYK if stroke else c.setFillColorCMYK)(*color)


def _visual(line: str) -> str:
    if any(unicodedata.bidirectional(ch) in ("R", "AL") for ch in line):
        return core._rtl_lines(line)
    return line


def draw(w: PdfWriter, widget) -> None:
    from .forms import _matrix

    rx0, ry0, rx1, ry1 = (float(v) for v in widget["/Rect"])
    mk = _obj(widget.get("/MK")) or DictionaryObject()
    matrix, bw, bh = _matrix(int(mk.get("/R", 0) or 0) % 360, abs(rx1 - rx0), abs(ry1 - ry0))
    if bw < 1 or bh < 1:
        return
    flags = int(_inherit(widget, "/Ff") or 0)
    kind = _inherit(widget, "/FT")
    da = _inherit(widget, "/DA")
    if da is None:
        form = _obj(w._root_object.get("/AcroForm")) or DictionaryObject()
        da = form.get("/DA")
    family, size, color = _style(str(da or ""))
    align = int(_inherit(widget, "/Q") or 0)
    values = _values(widget)
    choices = _choices(widget)
    listbox = kind == "/Ch" and not flags & COMBO
    names = dict(choices)
    if listbox:
        paras = [n for _, n in choices]
    else:
        paras = (names.get(values[0], values[0]) if values else "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    text = "\n".join(paras)
    if flags & PASSWORD and kind == "/Tx":
        text = "*" * len(text)
        paras = [text]
    multiline = kind == "/Tx" and bool(flags & MULTILINE)
    if not multiline and not listbox:
        paras = [" ".join(paras)]
    font = _font(text, family)
    room = max(4.0, bw - 4)

    buf = io.BytesIO()
    c = rlcanvas.Canvas(buf, pagesize=(bw, bh))
    bg = [float(x) for x in _obj(mk.get("/BG")) or []]
    bc = [float(x) for x in _obj(mk.get("/BC")) or []]
    if bg:
        _ink(c, bg)
        c.rect(0, 0, bw, bh, stroke=0, fill=1)
    if bc:
        _ink(c, bc, True)
        c.setLineWidth(1)
        c.rect(0.5, 0.5, bw - 1, bh - 1, stroke=1, fill=0)
    clip = c.beginPath()
    clip.rect(1, 1, max(0.0, bw - 2), max(0.0, bh - 2))
    c.clipPath(clip, stroke=0, fill=0)

    if multiline:
        fs = size or 10.0
        lines = annot.wrap(text, font, fs, room)
        while not size and fs > 4 and len(lines) * fs * 1.15 > bh - 2:
            fs -= 0.5
            lines = annot.wrap(text, font, fs, room)
    else:
        fs = size or max(4.0, min(12.0, (bh - 3) * 0.72))
        lines = paras
        widest = max((pdfmetrics.stringWidth(line, font, fs) for line in lines), default=0)
        if not size and widest > room:
            fs = max(4.0, fs * room / widest)
    lead = fs * 1.15
    y = bh - 2 - fs * 0.9 if multiline or listbox else (bh - fs * 0.72) / 2
    maxlen = int(_inherit(widget, "/MaxLen") or 0)
    comb = kind == "/Tx" and flags & COMB and maxlen and not multiline
    c.setFont(font, fs)
    for k, line in enumerate(lines):
        if y < -fs:
            break
        if listbox and choices[k][0] in values:
            c.setFillColorRGB(0.6, 0.75, 0.85)
            c.rect(1, y - fs * 0.28, bw - 2, lead, stroke=0, fill=1)
        _ink(c, color)
        line = _visual(line)
        if comb:
            for i, ch in enumerate(line[:maxlen]):
                c.drawCentredString((i + 0.5) * bw / maxlen, y, ch)
        else:
            tw = pdfmetrics.stringWidth(line, font, fs)
            c.drawString(2.0 if align == 0 else (bw - tw) / 2 if align == 1 else bw - 2 - tw, y, line)
        y -= lead
    c.showPage()
    c.save()

    fresh = PdfReader(io.BytesIO(buf.getvalue())).pages[0]
    w.__dict__.setdefault("_fs_sources", []).append(fresh.pdf)
    stream = DecodedStreamObject()
    stream.set_data(b"/Tx BMC\nq\n" + fresh.get_contents().get_data() + b"\nQ\nEMC\n")
    stream[NameObject("/Type")] = NameObject("/XObject")
    stream[NameObject("/Subtype")] = NameObject("/Form")
    stream[NameObject("/BBox")] = ArrayObject([FloatObject(0), FloatObject(0), FloatObject(round(bw, 4)), FloatObject(round(bh, 4))])
    stream[NameObject("/Matrix")] = ArrayObject(FloatObject(v) for v in matrix)
    stream[NameObject("/Resources")] = fresh["/Resources"].get_object().clone(w)
    widget[NameObject("/AP")] = DictionaryObject({NameObject("/N"): w._add_object(stream)})
