import re
from collections import Counter
from statistics import median

from app.services.pdf import bidi, layout, textedit
from app.services.pdf.textedit import ANGLE_TOL, _Line

ENDS = ".:!?。！？؟।"
NUMBERED = re.compile(r"^\(?(\d{1,3}|[a-zA-Z])[.)]\s")
STARTS = re.compile(r"^(?:[•●▪◦–‣∙·]|\(?\d{1,3}[.)]|\(?[a-zA-Z][.)])\s*\S")
MARK = re.compile(r"^(?:[•●▪◦‣∙·]|\d{1,3}\.)$")
RISEN =re.compile(r"^[\w*†‡§¶,()\[\]+\-−]{1,6}$")
WIDE = re.compile(f"[{bidi.CJK}]")
LIGATURES = {"ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl", "ﬅ": "st", "ﬆ": "st", "\u00ad": ""}


def rules(draws) -> list[tuple[float, float, float]]:
    out = []
    for d in draws:
        if d.kind != "path" or d.paint in ("n",):
            continue
        for sub in d.points:
            for (x0, y0), (x1, y1) in zip(sub, sub[1:]):
                if abs(y1 - y0) < 0.5 and abs(x1 - x0) > 6:
                    out.append((y0, min(x0, x1), max(x0, x1)))
    return out


def text_of(ln: _Line) -> str:
    return "".join(x.g.text for x in ln.glyphs)


class Flow:
    """Groups the lines of a page into whole paragraphs for translation: raised note numbers stay with their word, first-line
    and hanging indents hold together, and table rows, addresses and lists come apart. On a page whose only text is a
    recognised (invisible) layer it reads that layer."""

    def __init__(self) -> None:
        self.scan = False
        self.rules: list[tuple[float, float, float]] = []

    def lines(self, content, gs) -> list[_Line]:
        shown = [x for x in gs if x.g.render != 3]
        self.scan = not any(x.g.text.strip() for x in shown) and any(x.g.text.strip() for x in gs)
        self.rules = rules(content.draws)
        self.walls = textedit.walls(content.draws)
        return self._raised(textedit._lines(gs if self.scan else shown, self.walls))

    def _raised(self, lines: list[_Line]) -> list[_Line]:
        small = [s for s in lines if RISEN.match(text_of(s).strip())]
        gone = set()
        for s in small:
            for ln in lines:
                if ln is s or id(ln) in gone or abs(ln.a - s.a) >= ANGLE_TOL or s.size > 0.8 * ln.size:
                    continue
                rise = s.v - ln.v
                if not (0.08 * ln.size < rise < 0.75 * ln.size or -0.35 * ln.size < rise < -0.08 * ln.size):
                    continue
                if not ln.u0 - s.size * 3 <= s.u0 <= ln.u1 + 0.6 * ln.size or s.u1 < ln.u0 - 0.6 * ln.size:
                    continue
                if any(min(x.u1, s.u1) - max(x.u0, s.u0) > 0.5 * (s.u1 - s.u0) for x in ln.glyphs if x.g.text.strip()):
                    continue
                ln.glyphs = sorted([*ln.glyphs, *s.glyphs], key=lambda x: x.u0)
                ln.shadows.extend(s.shadows)
                ln.u0, ln.u1 = min(ln.u0, s.u0), max(ln.u1, s.u1)
                gone.add(id(s))
                break
        return self._marked(self._bridged([ln for ln in lines if id(ln) not in gone]))

    @staticmethod
    def _marked(lines: list[_Line]) -> list[_Line]:
        """A bullet or number set apart from its text by a tab becomes the start of that line."""
        out = list(lines)
        for m in lines:
            if not MARK.match(text_of(m).strip()):
                continue
            near = [o for o in out if o is not m and abs(o.a - m.a) < ANGLE_TOL and abs(o.v - m.v) < 0.35 * o.size and 0 <= o.u0 - m.u1 < 3 * o.size
                    and any(c.isalpha() for c in text_of(o))]
            if not near:
                continue
            ln = min(near, key=lambda o: o.u0)
            ln.glyphs = [*m.glyphs, *ln.glyphs]
            ln.shadows.extend(m.shadows)
            ln.u0 = m.u0
            out.remove(m)
        return out

    def _bridged(self, lines: list[_Line]) -> list[_Line]:
        """A raised number in the middle of a line left its two halves apart; they are one line again once it is between them."""
        out: list[_Line] = []
        for ln in sorted(lines, key=lambda x: (round(x.a, 2), -x.v, x.u0)):
            last = next((o for o in reversed(out[-6:]) if abs(o.a - ln.a) < ANGLE_TOL and abs(o.v - ln.v) < 0.1 * ln.size
                         and 0.93 <= o.size / ln.size <= 1.07 and -0.2 * ln.size <= ln.u0 - o.u1 <= 0.45 * ln.size), None)
            if last is not None and any(x.size < 0.8 * ln.size for x in (last.glyphs[-1], ln.glyphs[0])):
                last.glyphs.extend(ln.glyphs)
                last.shadows.extend(ln.shadows)
                last.u1 = ln.u1
                continue
            out.append(ln)
        return out

    def group(self, lines: list[_Line], fonts: dict) -> list[list[_Line]]:
        self._bold = {id(ln): self._all_bold(ln, fonts) for ln in lines}
        self._end = max((ln.u1 for ln in lines), default=0.0)
        self._free = {id(ln): self._beside(ln, lines) for ln in lines}
        sizes = [ln.size for ln in lines for _ in range(min(80, len(ln.glyphs)))]
        body = median(sizes) if sizes else 10.0
        paras: list[list[_Line]] = []
        for ln in lines:
            for p in reversed(paras[-8:]):
                if self._same(p, ln, body):
                    p.append(ln)
                    break
            else:
                paras.append([ln])
        return paras

    @staticmethod
    def _all_bold(ln: _Line, fonts: dict) -> bool:
        seen = [bool(getattr(fonts.get(x.g.font), "bold", False)) for x in ln.glyphs if x.g.text.strip()]
        return bool(seen) and sum(seen) > 0.9 * len(seen)

    def _beside(self, ln: _Line, lines: list[_Line]) -> float:
        """The empty width to the right of a short line of a few words, or 0 for any other line."""
        if len(text_of(ln).split()) > 4 or ln.u1 - ln.u0 > 12 * ln.size:
            return 0.0
        end = min([o.u0 for o in lines if o is not ln and abs(o.a - ln.a) < ANGLE_TOL and abs(o.v - ln.v) < 0.6 * ln.size and o.u0 >= ln.u1]
                  + [x for x, a, b in self.walls if x >= ln.u1 and a <= ln.v <= b] + [self._end])
        return end - ln.u1

    def _ruled(self, last: _Line, ln: _Line) -> bool:
        if abs(ln.a) >= ANGLE_TOL:
            return False
        lo, hi = min(last.u0, ln.u0), max(last.u1, ln.u1)
        return any(ln.v + 0.2 * ln.size < y < last.v - 0.02 * last.size and x0 <= lo - 1 and x1 >= hi + 1 for y, x0, x1 in self.rules)

    def _same(self, p: list[_Line], ln: _Line, body: float) -> bool:
        last, size = p[-1], p[-1].size
        slack = 0.25 if self.scan else 0.07
        if abs(ln.a - last.a) >= ANGLE_TOL or not 1 - slack <= ln.size / size <= 1 + slack:
            return False
        gap = last.v - ln.v
        if not 0.9 * size <= gap <= 1.75 * size:
            return False
        if len(p) > 1 and abs(gap - (p[0].v - p[1].v)) > (0.25 if self.scan else 0.15) * (p[0].v - p[1].v):
            return False
        if min(last.u1, ln.u1) - max(last.u0, ln.u0) < 0.3 * min(last.u1 - last.u0, ln.u1 - ln.u0):
            return False
        if self._bold[id(last)] != self._bold[id(ln)] or self._ruled(last, ln):
            return False
        words = text_of(ln).strip()
        before = text_of(last).strip()
        left = p[1].u0 if len(p) > 1 else p[0].u0
        right = max(x.u1 for x in [*p, ln])
        rtl = layout.RTL_RE.search(before) is not None
        centred = abs((ln.u0 + ln.u1) / 2 - (last.u0 + last.u1) / 2) < 0.3 * size and abs(ln.u0 - last.u0) > 0.5 * size
        if STARTS.match(words) and (abs(ln.u0 - p[0].u0) < 0.3 * size or ln.u0 > left + 0.5 * size) and not centred:
            return False
        if size <= 1.15 * body and self._free[id(last)] > 3 * size and (self._free[id(ln)] > 3 * size or len(p) > 1) and not centred:
            return False
        head = next((x for x in ln.glyphs if x.g.text.strip()), ln.glyphs[0])
        stop = next((x.u0 for x in ln.glyphs if x.u0 > head.u0 and not x.g.text.strip()), ln.u1)
        room = right - last.u1 if not rtl else last.u0 - min(x.u0 for x in [*p, ln])
        if room > (stop - head.u0) + 0.8 * size and not centred:
            if before[-1:] in ENDS or size <= 1.15 * body and room > 0.25 * (right - left):
                return False
        if centred:
            return True
        if rtl and abs(ln.u1 - last.u1) < 0.5 * size:
            return True
        if len(p) == 1:
            step = ln.u0 - p[0].u0
            if 0.5 * size <= step <= 4 * size and STARTS.match(before):
                return True
            if -4 * size <= step <= -0.5 * size and p[0].u1 >= ln.u1 - 4 * size:
                return True
        if abs(ln.u0 - left) < 0.5 * size:
            return True
        return abs(ln.u1 - last.u1) < 0.3 * size and not rtl and len(p) > 1

    @staticmethod
    def first(p: list[_Line]) -> float:
        """How far the first line is set in, in ems."""
        step = (p[0].u0 - p[1].u0) / p[0].size if len(p) > 1 else 0.0
        return round(step, 3) if 0.5 <= step <= 4 and abs((p[0].u0 + p[0].u1 - p[1].u0 - p[1].u1) / 2) > 0.3 * p[0].size else 0.0

    def align(self, p: list[_Line]) -> str:
        if not self.first(p):
            return textedit._align(p)
        tol = max(1.0, 0.25 * p[0].size)
        if any(abs(ln.u0 - p[1].u0) > tol for ln in p[1:]):
            return textedit._align(p)
        return "justify" if len(p) > 2 and all(abs(ln.u1 - p[0].u1) < tol for ln in p[:-1]) else "left"

    def runs(self, p: list[_Line], fonts: dict) -> list[dict]:
        whole = "".join(text_of(ln) for ln in p)
        rtl = len(layout.RTL_RE.findall(whole)) * 2 > sum(c.isalpha() for c in whole)
        lines = [self._chars(ln, fonts, rtl) for ln in p]
        out: list[dict] = []

        def put(ch: str, style: tuple) -> None:
            if out and (out[-1]["_s"] == style or ch == " "):
                out[-1]["t"] += ch
            else:
                out.append({"t": ch, "_s": style})

        tail = ""
        for chars in lines:
            if not chars:
                continue
            if out:
                if tail == "-" and len(out[-1]["t"]) > 1 and out[-1]["t"][-2].isalpha() and chars[0][0].islower():
                    out[-1]["t"] = out[-1]["t"][:-1]
                elif not (WIDE.match(tail) and WIDE.match(chars[0][0])):
                    put(" ", out[-1]["_s"])
            for ch, style in chars:
                put(ch, style)
            tail = chars[-1][0]
        return [r for r in out if r["t"]]

    @staticmethod
    def _chars(ln: _Line, fonts: dict, rtl: bool) -> list[tuple[str, tuple]]:
        chars: list[tuple[str, tuple]] = []
        prev = None
        main = Counter(round(x.size, 1) for x in ln.glyphs if x.g.text.strip()).most_common(1)
        size = main[0][0] if main else ln.size
        level = median([x.v for x in ln.glyphs if x.size > 0.85 * size] or [ln.v])
        for x in ln.glyphs:
            t = "".join(LIGATURES.get(c, c) for c in x.g.text) if x.g.text else "\ufffd"
            t = " " if t and not t.strip() else t
            f = fonts.get(x.g.font)
            rise = "sup" if x.size < 0.85 * size and x.v - level > 0.08 * size else "sub" if x.size < 0.85 * size and level - x.v > 0.06 * size else ""
            style = (bool(f and f.bold), bool(f and f.italic), textedit._hex(x.g.color), rise)
            if prev is not None and t != " " and x.u0 - prev.u1 > 0.15 * ln.size and chars and chars[-1][0] != " " and not rise:
                chars.append((" ", chars[-1][1]))
            if t == " " and (not chars or chars[-1][0] == " "):
                prev = x
                continue
            chars.extend((c, style) for c in t)
            prev = x
        while chars and chars[-1][0] == " ":
            chars.pop()
        text = "".join(c for c, _ in chars)
        if rtl:
            levs = bidi.levels(text, True)
            chars = [(bidi.unshape(bidi.MIRROR.get(c, c) if levs[i] % 2 else c), s) for i in bidi.order(levs) for c, s in [chars[i]]]
        return chars


def reading_order(paras: list[dict], rtl: bool = False) -> list[int]:
    """The paragraphs' places in reading order: columns one after another, tables row by row. Each gets the lane it stands in."""
    boxes = []
    for i, p in enumerate(paras):
        if abs(p["rot"]) < 1.5:
            lines = p["_p"]
            boxes.append({"i": i, "x0": min(ln.u0 for ln in lines), "x1": max(ln.u1 for ln in lines), "top": -lines[0].v, "bottom": -lines[-1].v,
                          "size": lines[0].size, "wide": median([ln.u1 - ln.u0 for ln in lines]), "lines": len(lines)})
    out: list[int] = []
    lanes = _lanes(boxes, rtl)
    for lane, group in enumerate(lanes):
        body = [b for b in group if b["lines"] > 1] if len(lanes) > 1 else []
        for b in group if body else ():
            paras[b["i"]]["_column"] = (min(x["x0"] for x in body), max(x["x1"] for x in body))
        for b in sorted(group, key=lambda b: (round(b["top"] / 3), -b["x1"] if rtl else b["x0"])):
            paras[b["i"]]["_lane"] = lane
            out.append(b["i"])
    return out + [i for i in range(len(paras)) if i not in out]


def _gutter(boxes: list[dict]) -> tuple[float, list[dict], list[dict], list[dict]] | None:
    """The widest-used vertical gap that has columns of running text on both sides, with what stands left, right and across it."""
    lo, hi = min(b["x0"] for b in boxes), max(b["x1"] for b in boxes)
    best = None
    for x in sorted({b["x0"] - 1 for b in boxes if b["lines"] > 1}):
        if not lo + 0.15 * (hi - lo) < x < hi - 0.15 * (hi - lo):
            continue
        left, right = [b for b in boxes if b["x1"] <= x], [b for b in boxes if b["x0"] >= x]
        across = [b for b in boxes if b["x0"] < x < b["x1"]]
        if sum(b["lines"] for b in left) < 3 or sum(b["lines"] for b in right) < 3 or len(across) > 0.35 * len(boxes):
            continue
        texts = [[b for b in side if b["lines"] > 1] for side in (left, right)]
        if not all(texts):
            continue
        ends = (max(b["x1"] for b in texts[0]), min(b["x0"] for b in texts[1]))
        if ends[1] - ends[0] < 0.8 * median([b["size"] for b in boxes]):
            continue
        start = min(b["x0"] for b in texts[0])
        if median([b["wide"] for b in texts[0]]) < 0.6 * (x - start) or median([b["wide"] for b in texts[1]]) < 0.6 * (max(b["x1"] for b in texts[1]) - x):
            continue
        weight = sum(b["lines"] for b in texts[0]) * sum(b["lines"] for b in texts[1]) / (1 + sum(b["lines"] for b in across))
        if best is None or weight > best[0]:
            best = (weight, (x, left, right, across))
    return best[1] if best else None


def _lanes(boxes: list[dict], rtl: bool, depth: int = 0) -> list[list[dict]]:
    found = _gutter(boxes) if len(boxes) > 1 and depth < 5 else None
    if found is None:
        return [boxes] if boxes else []
    _, left, right, across = found
    out: list[list[dict]] = []
    top = float("-inf")
    for bar in [*sorted(across, key=lambda b: b["top"]), None]:
        end = bar["top"] if bar else float("inf")
        for side in ((right, left) if rtl else (left, right)):
            out += _lanes([b for b in side if top <= b["top"] < end], rtl, depth + 1)
        if bar:
            out.append([bar])
            top = end
    return out
