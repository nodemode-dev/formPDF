import re

from pypdf import PdfWriter
from pypdf.generic import ArrayObject, DecodedStreamObject, DictionaryObject, FloatObject, IndirectObject, NameObject

from . import scripttext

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


def _style(da: str) -> tuple[str, float, tuple[float, ...]]:
    font = re.search(r"/(\S+)\s+([\d.]+)\s+Tf", da)
    face, size = (font.group(1), float(font.group(2))) if font else ("Helv", 0.0)
    family = "mono" if face.startswith("Cour") else "serif" if face.startswith("Ti") else "sans"
    color: tuple[float, ...] = (0.0,)
    found = re.search(r"((?:[\d.]+\s+){1,4})(g|rg|k)(?![A-Za-z])", da)
    if found:
        color = tuple(float(x) for x in found.group(1).split())
    return family, size, color


def _ink(color, stroke: bool = False) -> bytes:
    op = {1: "g", 3: "rg", 4: "k"}.get(len(color))
    if op is None:
        return b""
    return (" ".join(f"{v:.4f}" for v in color) + " " + (op.upper() if stroke else op)).encode()


def settle(w: PdfWriter) -> bool:
    """Draw the fields a print or a conversion would otherwise show empty or out of date."""
    form = _obj(w._root_object.get("/AcroForm"))
    if form is None:
        return False
    stale = bool(form.get("/NeedAppearances"))
    drawn = False
    for page in w.pages:
        for ref in _obj(page.get("/Annots")) or []:
            a = ref.get_object()
            if a.get("/Subtype") == "/Widget" and _inherit(a, "/FT") in ("/Tx", "/Ch") and _inherit(a, "/V") is not None and (stale or "/AP" not in a):
                redraw(w, a)
                drawn = True
    scripttext.finish(w)
    return drawn


def redraw(w: PdfWriter, widget) -> None:
    """draw, but a field that already shows some text keeps it when this computer cannot draw the value."""
    try:
        draw(w, widget)
    except scripttext.CannotDraw:
        normal = _obj((_obj(widget.get("/AP")) or {}).get("/N"))
        if not hasattr(normal, "get_data") or not re.search(rb"T[jJ]\b", normal.get_data()):
            raise


def draw(w: PdfWriter, widget) -> None:
    with scripttext.LOCK:
        _draw(w, widget)


def _draw(w: PdfWriter, widget) -> None:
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
    multiline = kind == "/Tx" and bool(flags & MULTILINE)
    if flags & PASSWORD and kind == "/Tx":
        paras = ["*" * len("\n".join(paras))]
    if not multiline and not listbox:
        paras = [" ".join(paras)]
    room = max(4.0, bw - 4)

    bg = [float(x) for x in _obj(mk.get("/BG")) or []]
    bc = [float(x) for x in _obj(mk.get("/BC")) or []]
    ops = [b"/Tx BMC", b"q"]
    if bg:
        ops += [_ink(bg), f"0 0 {bw:.3f} {bh:.3f} re f".encode()]
    if bc:
        ops += [_ink(bc, True), f"1 w 0.5 0.5 {bw - 1:.3f} {bh - 1:.3f} re S".encode()]
    ops.append(f"1 1 {max(0.0, bw - 2):.3f} {max(0.0, bh - 2):.3f} re W n".encode())

    try:
        shaped = [scripttext.Paragraph(p, family) for p in paras]
        if multiline:
            fs = size or 10.0
            lines = [(p, a, b) for p in shaped for a, b in p.wrap(room / fs)]
            while not size and fs > 4 and len(lines) * fs * 1.15 > bh - 2:
                fs -= 0.5
                lines = [(p, a, b) for p in shaped for a, b in p.wrap(room / fs)]
        else:
            fs = size or max(4.0, min(12.0, (bh - 3) * 0.72))
            lines = [(p, 0, len(p.text)) for p in shaped]
            widest = max((p.width() for p in shaped), default=0) * fs
            if not size and widest > room:
                fs = max(4.0, fs * room / widest)
        lead = fs * 1.15
        y = bh - 2 - fs * 0.9 if multiline or listbox else (bh - fs * 0.72) / 2
        maxlen = int(_inherit(widget, "/MaxLen") or 0)
        comb = kind == "/Tx" and flags & COMB and maxlen and not multiline
        fonts: dict = {}
        for k, (p, a, b) in enumerate(lines):
            if y < -fs:
                break
            if listbox and choices[k][0] in values:
                ops.append(f"0.6 0.75 0.85 rg 1 {y - fs * 0.28:.3f} {bw - 2:.3f} {lead:.3f} re f".encode())
            ops.append(_ink(color))
            if comb:
                for i, (s, e) in enumerate(p.cells()[:maxlen]):
                    x = (i + 0.5) * bw / maxlen - p.width(s, e) * fs / 2
                    ops.append(scripttext.show(w, p.glyphs(s, e), x, y, fs, fonts, p.text[s:e]))
            else:
                tw = p.width(a, b) * fs
                x = 2.0 if align == 0 else (bw - tw) / 2 if align == 1 else bw - 2 - tw
                ops.append(scripttext.show(w, p.glyphs(a, b), x, y, fs, fonts, p.text[a:b]))
            y -= lead
    except scripttext.CannotDraw as exc:
        name = _name(widget)
        raise scripttext.CannotDraw(f'The field "{name}" cannot be drawn: {exc}. Install a font for that language, or change the text.'
                                    if "no font" in str(exc) else f'The field "{name}" cannot be drawn: {exc}.') from None
    ops += [b"Q", b"EMC", b""]

    stream = DecodedStreamObject()
    stream.set_data(b"\n".join(ops))
    stream[NameObject("/Type")] = NameObject("/XObject")
    stream[NameObject("/Subtype")] = NameObject("/Form")
    stream[NameObject("/BBox")] = ArrayObject([FloatObject(0), FloatObject(0), FloatObject(round(bw, 4)), FloatObject(round(bh, 4))])
    stream[NameObject("/Matrix")] = ArrayObject(FloatObject(v) for v in matrix)
    resources = DictionaryObject()
    if fonts:
        resources[NameObject("/Font")] = DictionaryObject(fonts)
    stream[NameObject("/Resources")] = resources
    kept = _own_stream(w, widget)
    if kept is not None:
        w._replace_object(kept, stream)
    widget[NameObject("/AP")] = DictionaryObject({NameObject("/N"): kept if kept is not None else w._add_object(stream)})


def _own_stream(w: PdfWriter, widget):
    """In a signed file the field's drawing is written over, not left behind changed, or the signature check reads it as tampering."""
    if not getattr(w, "incremental", False):
        return None
    normal = lambda a: (_obj(a.get("/AP")) or {}).raw_get("/N") if "/N" in (_obj(a.get("/AP")) or {}) else None
    ref = normal(widget)
    if not isinstance(ref, IndirectObject) or not hasattr(ref.get_object(), "get_data"):
        return None
    users = 0
    for page in w.pages:
        for annot in _obj(page.get("/Annots")) or []:
            other = normal(annot.get_object())
            users += isinstance(other, IndirectObject) and other.idnum == ref.idnum
    return ref if users == 1 else None


def _name(widget) -> str:
    parts, node = [], widget
    while node is not None:
        node = node.get_object()
        if "/T" in node:
            parts.append(str(node["/T"]))
        node = node.get("/Parent")
    return ".".join(reversed(parts))
