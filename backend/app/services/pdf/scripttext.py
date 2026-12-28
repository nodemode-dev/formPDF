"""Text in any script for PDF content: font per character, direction, joining, and the embedded subset."""
import hashlib
import io
import re
import threading
import unicodedata
from functools import lru_cache

from pypdf import PdfWriter
from pypdf.generic import ArrayObject, DecodedStreamObject, DictionaryObject, NameObject, NumberObject, TextStringObject

from . import fontkit

try:
    import uharfbuzz as hb
except ImportError:
    hb = None


LOCK = threading.RLock()  # the fonts cached below read their tables on demand


class CannotDraw(ValueError):
    pass


PREFERRED = ("Noto Sans", "Noto Sans Arabic", "Noto Naskh Arabic", "Noto Sans Hebrew", "DejaVu Sans", "Arial", "Segoe UI",
             "Geeza Pro", "Nirmala UI", "Kohinoor Devanagari", "Leelawadee UI", "Thonburi", "Arial Unicode MS", "FreeSans", "FreeSerif")
CJK = {"ja": ("Noto Sans CJK JP", "Yu Gothic", "Meiryo", "Hiragino Sans", "MS Gothic"),
       "ko": ("Noto Sans CJK KR", "Malgun Gothic", "Apple SD Gothic Neo"),
       "zh": ("Noto Sans CJK SC", "Microsoft YaHei", "PingFang SC", "SimSun")}
_NEEDS_HB = re.compile("[\u0700-\u074f\u07c0-\u08ff\u0900-\u0dff\u0f00-\u109f\u1780-\u18af\ua800-\uabff\U00011000-\U00011fff\U0001e900-\U0001e95f]")
_IGNORED = re.compile("[\u00ad\u034f\u061c\u180e\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufe00-\ufe0f\ufeff]")
_WIDE = "\u2e80-\u303e\u3041-\u33ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uff00-\uff60\U00020000-\U0003ffff"
_CLOSERS = "\u3001\u3002\uff0c\uff0e\u300d\u300f\uff09\u3011\uff01\uff1f\u30fc"
_TOKEN = re.compile(rf" +|[{_WIDE}][{_CLOSERS}]*|[^ {_WIDE}]+")


def clean(text: str) -> str:
    return "".join(" " if ch == "\t" else ch for ch in unicodedata.normalize("NFC", text) if ch == "\t" or unicodedata.category(ch) != "Cc")


# direction (the Unicode bidirectional algorithm without explicit embeddings, which field values do not carry)

def levels(text: str) -> tuple[int, list[int]]:
    kinds = [unicodedata.bidirectional(ch) or "L" for ch in text]
    base = next((0 if k == "L" else 1 for k in kinds if k in ("L", "R", "AL")), 0)
    edge = "R" if base else "L"
    t = list(kinds)
    for i, k in enumerate(t):
        if k == "NSM":
            t[i] = t[i - 1] if i else edge
        elif k not in ("L", "R", "AL", "EN", "ES", "ET", "AN", "CS", "B", "S", "WS", "ON"):
            t[i] = "ON"
    strong = edge
    for i, k in enumerate(t):
        if k in ("L", "R", "AL"):
            strong = k
        elif k == "EN" and strong == "AL":
            t[i] = "AN"
    t = ["R" if k == "AL" else k for k in t]
    for i in range(1, len(t) - 1):
        if t[i] in ("ES", "CS") and t[i - 1] == t[i + 1] == "EN":
            t[i] = "EN"
        elif t[i] == "CS" and t[i - 1] == t[i + 1] == "AN":
            t[i] = "AN"
    for m in list(re.finditer("T+", "".join("T" if k == "ET" else "E" if k == "EN" else "x" for k in t))):
        a, b = m.span()
        if (a and t[a - 1] == "EN") or (b < len(t) and t[b] == "EN"):
            t[a:b] = ["EN"] * (b - a)
    t = ["ON" if k in ("ES", "ET", "CS") else k for k in t]
    strong = edge
    for i, k in enumerate(t):
        if k in ("L", "R"):
            strong = k
        elif k == "EN" and strong == "L":
            t[i] = "L"
    _brackets(text, t, edge)
    i = 0
    while i < len(t):
        if t[i] not in ("ON", "WS", "S", "B"):
            i += 1
            continue
        j = i
        while j < len(t) and t[j] in ("ON", "WS", "S", "B"):
            j += 1
        before = edge if not i else "L" if t[i - 1] == "L" else "R"
        after = edge if j == len(t) else "L" if t[j] == "L" else "R"
        t[i:j] = [before if before == after else edge] * (j - i)
        i = j
    out = []
    for k in t:
        if base:
            out.append(1 if k == "R" else 2)
        else:
            out.append(1 if k == "R" else 2 if k in ("AN", "EN") else 0)
    return base, out


def _brackets(text: str, t: list[str], edge: str) -> None:
    pairs, stack = [], []
    for i, ch in enumerate(text):
        if t[i] != "ON":
            continue
        if ch in "([{\u00ab\u2039\u3008\u300a\u300c\uff08":
            stack.append((")]}\u00bb\u203a\u3009\u300b\u300d\uff09"["([{\u00ab\u2039\u3008\u300a\u300c\uff08".index(ch)], i))
            continue
        for k in range(len(stack) - 1, -1, -1):
            if stack[k][0] == ch:
                pairs.append((stack[k][1], i))
                del stack[k:]
                break
    side = lambda k: "L" if k == "L" else "R" if k in ("R", "AN", "EN") else None
    for a, b in sorted(pairs):
        inside = {side(k) for k in t[a + 1:b]} - {None}
        if not inside:
            continue
        if edge in inside:
            got = edge
        else:
            got = next((side(t[k]) for k in range(a - 1, -1, -1) if side(t[k])), edge)
        t[a] = t[b] = got


# Arabic joining without HarfBuzz, from the presentation forms Unicode lists for each letter

@lru_cache(maxsize=1)
def _forms() -> tuple[dict[str, dict[str, str]], dict[tuple[str, str], dict[str, str]]]:
    one: dict[str, dict[str, str]] = {}
    two: dict[tuple[str, str], dict[str, str]] = {}
    for cp in range(0xFB50, 0xFEFF):
        parts = unicodedata.decomposition(chr(cp)).split()
        if len(parts) == 2 and parts[0] in ("<isolated>", "<final>", "<initial>", "<medial>"):
            one.setdefault(chr(int(parts[1], 16)), {})[parts[0][1:-1]] = chr(cp)
        elif len(parts) == 3 and parts[1] == "0644" and parts[2] in ("0622", "0623", "0625", "0627"):
            two.setdefault(("\u0644", chr(int(parts[2], 16))), {})[parts[0][1:-1]] = chr(cp)
    return one, two


def _joined(text: str) -> list[tuple[str, int]]:
    """(character to draw, index in text) in reading order, with Arabic letters in their joined forms."""
    one, two = _forms()
    solid = [i for i, ch in enumerate(text) if unicodedata.category(ch) != "Mn"]
    dual = lambda ch: ch in "\u0640\u200d" or "initial" in one.get(ch, {})
    takes = lambda ch: ch in "\u0640\u200d" or "final" in one.get(ch, {})
    out = {i: ch for i, ch in enumerate(text)}
    for n, i in enumerate(solid):
        ch = text[i]
        if i not in out or ch not in one:
            continue
        prev = text[solid[n - 1]] if n else ""
        nxt = text[solid[n + 1]] if n + 1 < len(solid) else ""
        right = bool(prev) and dual(prev) and takes(ch)
        if (ch, nxt) in two:
            out[i] = two[(ch, nxt)].get("final" if right else "isolated", ch)
            del out[solid[n + 1]]
            continue
        left = bool(nxt) and dual(ch) and takes(nxt)
        out[i] = one[ch].get("medial" if right and left else "final" if right else "initial" if left else "isolated", ch)
    return [(ch, i) for i, ch in sorted(out.items())]


# fonts

@lru_cache(maxsize=64)
def _open(face):
    from fontTools.ttLib import TTFont

    return TTFont(face[0], fontNumber=face[1], lazy=True)


@lru_cache(maxsize=64)
def _hbfont(face):
    return hb.Font(hb.Face(hb.Blob.from_file_path(face[0]), face[1]))


def _kit(family: str) -> list:
    order = [family] + [f for f in fontkit.FAMILIES if f != family]
    return [(str(p), 0, False) for p in (fontkit.path(f) for f in order) if p is not None]


def _chain(family: str, text: str):
    yield from _kit(family)
    system = fontkit.system_families()
    lang = "ja" if re.search("[\u3040-\u30ff]", text) else "ko" if re.search("[\uac00-\ud7a3]", text) else "zh"
    wide = CJK[lang] + tuple(n for k, names in CJK.items() if k != lang for n in names)
    first = [n for n in PREFERRED + wide if n in system]
    rest = sorted((n for n in system if n not in first),
                  key=lambda n: (n.startswith(("Unifont", "Last")), "Mono" in n, not n.startswith("Noto")))
    for name in first + rest:
        yield system[name][(False, False)]


def _clusters(text: str):
    start = 0
    for i in range(1, len(text) + 1):
        if i < len(text) and (unicodedata.category(text[i])[0] == "M" or text[i] in "\u200c\u200d"
                              or text[i - 1] == "\u200d" or unicodedata.combining(text[i - 1]) == 9):
            continue
        yield start, i
        start = i


def _script(ch: str) -> str | None:
    if unicodedata.category(ch)[0] != "L":
        return None
    return unicodedata.name(ch, "? ").split(" ")[0]


class Paragraph:
    """One paragraph in reading order, ready to be measured and laid out line by line."""

    def __init__(self, text: str, family: str = "sans"):
        self.text = clean(text)
        self.base, self.levels = levels(self.text)
        if hb is None and _NEEDS_HB.search(self.text):
            raise CannotDraw("its letters have to be joined, which this device cannot do for that script")
        self.drawn = _joined(self.text) if hb is None else [(ch, i) for i, ch in enumerate(self.text)]
        self.faces: list = [None] * len(self.text)
        self.scripts: list[str] = [""] * len(self.text)
        self._pick(family)
        script = next((s for s in map(_script, self.text) if s), "")
        for i, ch in enumerate(self.text):
            script = _script(ch) or script
            self.scripts[i] = script
        self._seen: dict = {}

    def _pick(self, family: str) -> None:
        need: dict[tuple[int, int], set[int]] = {}
        shown = dict((i, ch) for ch, i in self.drawn)
        for a, b in _clusters(self.text):
            need[(a, b)] = {ord(shown[i]) for i in range(a, b) if i in shown and not _IGNORED.match(shown[i])}
        chain = _chain(family, self.text)
        known: list = []
        previous = None

        def find(cps):
            for face in known:
                if cps <= fontkit._cmap(face):
                    return face
            for face in chain:
                try:
                    have = fontkit._cmap(face)
                except Exception:
                    continue
                known.append(face)
                if cps <= have:
                    return face
            return None

        missing: list[str] = []
        for (a, b), cps in need.items():
            if not known:
                find(set())
            if previous is not None and known and not cps <= fontkit._cmap(known[0]) and cps <= fontkit._cmap(previous):
                face = previous
            else:
                face = find(cps)
            if face is None:
                missing += [ch for ch in self.text[a:b] if ch not in missing]
                continue
            previous = face
            self.faces[a:b] = [face] * (b - a)
        if missing:
            raise CannotDraw(f"no font on this computer has the letters {' '.join(missing[:8])}")

    def _runs(self, a: int, b: int) -> list[tuple[int, int, int]]:
        lv = self.levels[a:b]
        for k in range(len(lv) - 1, -1, -1):
            if not self.text[a + k].isspace():
                break
            lv[k] = self.base
        runs = []
        start = 0
        for k in range(1, len(lv) + 1):
            if k < len(lv) and lv[k] == lv[start] and self.faces[a + k] == self.faces[a + start] and self.scripts[a + k] == self.scripts[a + start]:
                continue
            runs.append((a + start, a + k, lv[start]))
            start = k
        if runs:
            for level in range(max(r[2] for r in runs), 0, -1):
                k = 0
                while k < len(runs):
                    j = k
                    while j < len(runs) and runs[j][2] >= level:
                        j += 1
                    runs[k:j] = runs[k:j][::-1]
                    k = max(j, k + 1)
        return runs

    def glyphs(self, a: int, b: int) -> list[tuple]:
        """(face, glyph, x, y, source text) from left to right, in ems, for the characters a to b."""
        if (a, b) in self._seen:
            return self._seen[(a, b)]
        out: list[tuple] = []
        x = 0.0
        for start, end, level in self._runs(a, b):
            face = self.faces[start]
            font = _open(face)
            upem = font["head"].unitsPerEm
            got = self._shape(face, start, end, level % 2) if hb else self._plain(face, start, end, level % 2)
            cuts = sorted({c for _, c, *_ in got}) + [end]
            told: set[int] = set()
            for gid, cluster, advance, dx, dy in got:
                source = "\u200b" if cluster in told else self.text[cluster:cuts[cuts.index(cluster) + 1]]
                told.add(cluster)
                if gid:
                    out.append((face, gid, x + dx / upem, dy / upem, source))
                x += advance / upem
        self._seen[(a, b)] = out
        self._seen[("w", a, b)] = x
        return out

    def _shape(self, face, a: int, b: int, rtl: int) -> list[tuple]:
        buf = hb.Buffer()
        buf.add_str(self.text, a, b - a)
        buf.guess_segment_properties()
        buf.direction = "rtl" if rtl else "ltr"
        if re.search("[\u3040-\u30ff]", self.text):
            buf.language = "ja"
        hb.shape(_hbfont(face), buf, {})
        return [(i.codepoint, i.cluster, p.x_advance, p.x_offset, p.y_offset) for i, p in zip(buf.glyph_infos, buf.glyph_positions)]

    def _plain(self, face, a: int, b: int, rtl: int) -> list[tuple]:
        font = _open(face)
        cmap, order, hmtx = font.getBestCmap(), font.getReverseGlyphMap(), font["hmtx"]
        groups: list[list] = []
        for ch, i in self.drawn:
            if not a <= i < b or _IGNORED.match(ch):
                continue
            mark = unicodedata.category(ch) == "Mn"
            if rtl:
                ch = _mirror(ch)
            name = cmap.get(ord(ch))
            item = (order[name] if name else 0, i, 0 if mark else hmtx[name][0] if name else 0, 0, 0)
            if mark and groups:
                shape = font["glyf"][name] if name and "glyf" in font else None
                if shape is not None and shape.numberOfContours:
                    item = (item[0], i, 0, -groups[-1][0][2] / 2 - (shape.xMin + shape.xMax) / 2, 0)
                groups[-1].append(item)
            else:
                groups.append([item])
        if rtl:
            groups.reverse()
        return [item for group in groups for item in group]

    def cells(self) -> list[tuple[int, int]]:
        """One span per character as it is seen, from left to right, for comb fields."""
        spans = list(_clusters(self.text))
        out: list[tuple[int, int]] = []
        for a, b, level in self._runs(0, len(self.text)):
            inside = [s for s in spans if a <= s[0] < b]
            out += inside[::-1] if level % 2 else inside
        return out

    def width(self, a: int = 0, b: int | None = None) -> float:
        b = len(self.text) if b is None else b
        if ("w", a, b) not in self._seen:
            self.glyphs(a, b)
        return self._seen[("w", a, b)]

    def wrap(self, room: float) -> list[tuple[int, int]]:
        """Line spans that fit into a width given in ems."""
        lines: list[tuple[int, int]] = []
        start = end = 0
        for m in _TOKEN.finditer(self.text):
            if m.group()[0] == " " or self.width(start, m.end()) <= room:
                end = m.end()
                continue
            if end > start:
                lines.append((start, end))
                start = m.start()
            end = m.end()
            while self.width(start, end) > room:
                cuts = [b for _, b in _clusters(self.text[:end]) if start < b < end]
                if not cuts:
                    break
                cut = next((c for c in reversed(cuts) if self.width(start, c) <= room), cuts[0])
                lines.append((start, cut))
                start = cut
        lines.append((start, end))
        return lines


def _mirror(ch: str) -> str:
    if not unicodedata.mirrored(ch):
        return ch
    for pair in ("()", "[]", "{}", "<>", "\u00ab\u00bb", "\u2039\u203a", "\u2264\u2265", "\u3008\u3009", "\u300a\u300b", "\u300c\u300d", "\uff08\uff09"):
        if ch in pair:
            return pair[1 - pair.index(ch)]
    return ch


# writing

def _fonts(w: PdfWriter) -> dict:
    return w.__dict__.setdefault("_fp_text_fonts", {})


def _entry(w: PdfWriter, face) -> dict:
    fonts = _fonts(w)
    if face not in fonts:
        holder = DictionaryObject()
        fonts[face] = {"name": f"FpT{len(fonts) + 1}", "dict": holder, "ref": w._add_object(holder), "used": {}}
    return fonts[face]


def show(w: PdfWriter, glyphs: list[tuple], x: float, y: float, size: float, resources: dict, source: str) -> bytes:
    """Operators that draw one line at x, y; the fonts they use are added to resources."""
    if not glyphs:
        return b""
    out = [b"/Span <</ActualText <FEFF" + source.encode("utf-16-be").hex().encode() + b">>> BDC", b"BT"]
    current = None
    for face, gid, gx, gy, text in glyphs:
        entry = _entry(w, face)
        entry["used"].setdefault(gid, text)
        resources[NameObject("/" + entry["name"])] = entry["ref"]
        if entry["name"] != current:
            current = entry["name"]
            out.append(f"/{current} {size:.3f} Tf".encode())
        out.append(f"1 0 0 1 {x + gx * size:.3f} {y + gy * size:.3f} Tm <{gid:04X}> Tj".encode())
    out += [b"ET", b"EMC"]
    return b"\n".join(out)


def _stream(w: PdfWriter, data: bytes, extra: dict | None = None):
    s = DecodedStreamObject()
    s.set_data(data)
    s = s.flate_encode()
    for k, v in (extra or {}).items():
        s[NameObject(k)] = v
    return w._add_object(s)


def finish(w: PdfWriter) -> None:
    """Embed the glyphs drawn so far. Call before the writer is written."""
    for face, entry in _fonts(w).items():
        if entry["used"]:
            _embed(w, face, entry["dict"], entry["used"])


def _embed(w: PdfWriter, face, holder: DictionaryObject, used: dict[int, str]) -> None:
    from fontTools import subset
    from fontTools.ttLib import TTFont

    ft = TTFont(face[0], fontNumber=face[1])
    try:
        order = ft.getGlyphOrder()
        names = {gid: order[gid] for gid in used}
        scale = 1000 / ft["head"].unitsPerEm
        widths = {gid: round(ft["hmtx"][name][0] * scale) for gid, name in names.items()}
        hhea, head = ft["hhea"], ft["head"]
        box = [round(v * scale) for v in (head.xMin, head.yMin, head.xMax, head.yMax)]
        ascent, descent = round(hhea.ascent * scale), round(hhea.descent * scale)
        postscript = re.sub(r"[^A-Za-z0-9-]", "", ft["name"].getDebugName(6) or "") or "Font"
        opts = subset.Options(layout_features=[], layout_closure=False, notdef_outline=True, glyph_names=False, hinting=False,
                              desubroutinize=True, name_IDs=["*"], name_languages=["*"])
        opts.drop_tables += ["GSUB", "GPOS", "GDEF", "BASE", "JSTF", "kern", "morx", "fvar", "gvar", "avar", "cvar", "HVAR", "MVAR",
                             "STAT", "COLR", "CPAL", "SVG ", "sbix", "CBDT", "CBLC", "FFTM", "meta", "DSIG"]
        cut = subset.Subsetter(opts)
        cut.populate(glyphs=list(names.values()))
        cut.subset(ft)
        if "CFF " in ft:
            fontkit._quadratic(ft)
        now = {name: i for i, name in enumerate(ft.getGlyphOrder())}
        program = io.BytesIO()
        ft.save(program)
    finally:
        ft.close()
    program = program.getvalue()
    table = bytearray(2 * (max(used) + 1))
    for gid, name in names.items():
        table[2 * gid:2 * gid + 2] = now[name].to_bytes(2, "big")
    tag = "".join(chr(65 + b % 26) for b in hashlib.sha256(program).digest()[:6])
    base = NameObject(f"/{tag}+{postscript}")
    arr = lambda values: ArrayObject(NumberObject(v) for v in values)
    descriptor = w._add_object(DictionaryObject({
        NameObject("/Type"): NameObject("/FontDescriptor"), NameObject("/FontName"): base, NameObject("/Flags"): NumberObject(4),
        NameObject("/FontBBox"): arr(box), NameObject("/ItalicAngle"): NumberObject(0), NameObject("/Ascent"): NumberObject(ascent),
        NameObject("/Descent"): NumberObject(descent), NameObject("/CapHeight"): NumberObject(ascent), NameObject("/StemV"): NumberObject(80),
        NameObject("/FontFile2"): _stream(w, program, {"/Length1": NumberObject(len(program))}),
    }))
    sizes = ArrayObject()
    for gid in sorted(widths):
        sizes += [NumberObject(gid), arr([widths[gid]])]
    descendant = w._add_object(DictionaryObject({
        NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/CIDFontType2"), NameObject("/BaseFont"): base,
        NameObject("/CIDSystemInfo"): DictionaryObject({NameObject("/Registry"): TextStringObject("Adobe"),
                                                        NameObject("/Ordering"): TextStringObject("Identity"),
                                                        NameObject("/Supplement"): NumberObject(0)}),
        NameObject("/FontDescriptor"): descriptor, NameObject("/DW"): NumberObject(1000), NameObject("/W"): sizes,
        NameObject("/CIDToGIDMap"): _stream(w, bytes(table)),
    }))
    pairs = [f"<{gid:04X}> <{(text or chr(0x200b)).encode('utf-16-be').hex().upper()}>" for gid, text in sorted(used.items())]
    cmap = ["/CIDInit /ProcSet findresource begin", "12 dict begin", "begincmap",
            "/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def", "/CMapName /Adobe-Identity-UCS def",
            "/CMapType 2 def", "1 begincodespacerange", "<0000> <FFFF>", "endcodespacerange"]
    for k in range(0, len(pairs), 100):
        cmap += [f"{len(pairs[k:k + 100])} beginbfchar", *pairs[k:k + 100], "endbfchar"]
    cmap += ["endcmap", "CMapName currentdict /CMap defineresource pop", "end", "end"]
    holder.update({
        NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type0"), NameObject("/BaseFont"): base,
        NameObject("/Encoding"): NameObject("/Identity-H"), NameObject("/DescendantFonts"): ArrayObject([descendant]),
        NameObject("/ToUnicode"): _stream(w, "\n".join(cmap).encode("ascii")),
    })
