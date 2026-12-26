from app.services.pdf import core, textedit

from .flow import rules

MARGIN = 18.0


class Area:
    """What stands around a paragraph on its page, so its translation can use the free space and no more."""

    def __init__(self, page, found: list[dict], draws, added: list[dict]) -> None:
        x0, y0, x1, y1 = core.view_box(page)
        self.W, self.H = x1 - x0, y1 - y0
        self.text = [(p["x"], p["y"], p["x"] + p["w"], p["y"] + p["h"], p["key"]) for p in found]
        self.text += [(v["x"], v["y"], v["x"] + v["w"], v["y"] + v["h"], f"item:{v['id']}") for v in added]
        self.walls = [(x - x0, y1 - b, y1 - a) for x, a, b in textedit.walls(draws)]
        self.rules = [(y1 - y, a - x0, b - x0) for y, a, b in rules(draws)]
        self.pictures = []
        for d in draws:
            if d.kind == "image" and d.box:
                a, b, c, e = d.box
                self.pictures.append((a - x0, y1 - e, c - x0, y1 - b))
        body = [t for t in self.text if t[2] - t[0] > 4]
        self.left = min((t[0] for t in body), default=36.0)
        self.right = min(self.W - MARGIN, max([t[2] for t in body] + [self.W - max(self.left, MARGIN)]))
        self.bottom = min(self.H - MARGIN, max([t[3] for t in body] + [self.H - min((t[1] for t in body), default=36.0)]))

    def _boxes(self, p: dict):
        x, y = p["x"] + p["w"] / 2, p["y"] + p["h"] / 2
        for a, b, c, d, key in self.text:
            if key != p["key"]:
                yield a, b, c, d
        for a, b, c, d in self.pictures:
            if not (a <= x <= c and b <= y <= d):
                yield a, b, c, d

    def sides(self, p: dict, near: float = 3.0) -> tuple[float, float, str, str]:
        """How far a paragraph could widen to the left and right, and what stops it there: the margin, a column, a rule or other text."""
        size = p["font"]["size"]
        x0, x1 = p["x"], p["x"] + p["w"]
        top, low = p["y"], p["y"] + p["h"]
        lo, hi, by_lo, by_hi = min(self.left, x0), max(self.right, x1), "margin", "margin"
        if p.get("_column"):
            a, b = p["_column"]
            if a <= x0 + size and b >= x1 - size:
                lo, hi, by_lo, by_hi = min(a, x0), max(b, x1), "column", "column"
        beside = [x for x, a, b in self.walls if not (b < top + 0.2 * size or a > low - 0.2 * size)]
        ends = {"lo": any(x <= x0 + 0.1 * size for x in beside), "hi": any(x >= x1 - 0.1 * size for x in beside)}
        for a, b, c, d in self._boxes(p):
            reach = near * min(size, 12.0)
            level = not (d < top + 0.3 * size or b > low - 0.3 * size)
            if d < top - reach or b > low + reach:
                continue
            if a >= x1 - 0.2 * size and a - 0.6 * size < hi and (level or not ends["hi"]):
                hi, by_hi = a - 0.6 * size, "text"
            if c <= x0 + 0.2 * size and c + 0.6 * size > lo and (level or not ends["lo"]):
                lo, by_lo = c + 0.6 * size, "text"
        for x, a, b in self.walls:
            if b < top + 0.2 * size or a > low - 0.2 * size:
                continue
            if x >= x1 - 0.1 * size and x - 2 <= hi + 2:
                hi, by_hi = x - 2, "wall"
            if x <= x0 + 0.1 * size and x + 2 >= lo - 2:
                lo, by_lo = x + 2, "wall"
        if by_lo == by_hi == "wall":
            pad = min(4.0, max(0.0, min(x0 - lo, hi - x1)))
            lo, hi = lo + pad, hi - pad
        return min(lo, x0), max(hi, x1), by_lo, by_hi

    def align(self, p: dict, given: str, lines: int) -> str:
        """How a single line is really set: one line says nothing by itself, the room on both sides of it does."""
        if lines > 1 or given != "left" or abs(p["rot"]) > 1:
            return given
        size, x0, x1 = p["font"]["size"], p["x"], p["x"] + p["w"]
        lo, hi, by_lo, by_hi = self.sides(p, 0.3)
        before, after = x0 - lo, hi - x1
        if "text" not in (by_lo, by_hi) and before > 1.5 * size and abs(before - after) < max(2.0, 0.04 * (hi - lo)):
            return "center"
        return "right" if by_hi != "text" and before > 2.5 * size and after < size and after < 0.35 * before else "left"

    def frame(self, p: dict, align: str, lines: int) -> tuple[float, float]:
        """x and width: a single line may widen into free space on the side it grows to, more lines keep the measure they had."""
        x, w = p["x"], p["w"]
        if abs(p["rot"]) > 1:
            return x, w * 1.3 if lines == 1 else w
        lo, hi, by_lo, by_hi = self.sides(p)
        if lines > 1 and not (by_lo == by_hi == "wall"):
            return x, w
        if align == "center":
            lo, hi, _, _ = self.sides(p, 0.3)
            half = min(x + w / 2 - lo, hi - x - w / 2)
            return x + w / 2 - half, 2 * half
        return (lo, x + w - lo) if align == "right" else (x, hi - x)

    def floor(self, p: dict, x0: float, x1: float) -> float:
        size, low = p["font"]["size"], p["y"] + p["h"]
        end = max(self.bottom, low)
        for a, b, c, d in self._boxes(p):
            if b >= low - 0.35 * size and min(c, x1) - max(a, x0) > 0.5:
                end = min(end, b - min(max(0.0, b - low), 0.35 * size) if b > low else b + 0.1 * size)
        for y, a, b in self.rules:
            if y >= low - 0.45 * size and min(b, x1) - max(a, x0) > 0.5:
                end = min(end, y)
        return max(end, low)
