import re
import unicodedata
from functools import lru_cache

STRONG_RTL = ("R", "AL")
CONTROLS = {"LRE", "RLE", "LRO", "RLO", "PDF", "LRI", "RLI", "FSI", "PDI", "BN"}
COMPLEX = re.compile("[\u0900-\u0fff\u1000-\u109f\u1780-\u17ff]")
MIRROR = dict(zip("()[]{}<>\u00ab\u00bb\u2039\u203a\u2264\u2265\u2045\u2046", ")(][}{><\u00bb\u00ab\u203a\u2039\u2265\u2264\u2046\u2045"))
OPENERS = {"(": ")", "[": "]", "{": "}", "\u2045": "\u2046", "\u27e8": "\u27e9", "\u3008": "\u3009", "\u300c": "\u300d"}


def direction(text: str) -> str:
    for ch in text:
        c = unicodedata.bidirectional(ch)
        if c in STRONG_RTL:
            return "rtl"
        if c == "L":
            return "ltr"
    return "ltr"


def has_rtl(text: str) -> bool:
    return any(unicodedata.bidirectional(ch) in STRONG_RTL for ch in text)


def _strong(c: str) -> str | None:
    return "L" if c == "L" else "R" if c in ("R", "AL", "EN", "AN") else None


def _weak(cls: list[str], sos: str) -> None:
    prev, strong = sos, sos
    for i, c in enumerate(cls):
        if c == "NSM":
            c = cls[i] = prev
        if c == "EN" and strong == "AL":
            c = cls[i] = "AN"
        if c in ("L", "R", "AL"):
            strong = c
        prev = c
    cls[:] = ["R" if c == "AL" else c for c in cls]
    for i in range(1, len(cls) - 1):
        a, b = cls[i - 1], cls[i + 1]
        if cls[i] == "ES" and a == b == "EN":
            cls[i] = "EN"
        elif cls[i] == "CS" and a == b and a in ("EN", "AN"):
            cls[i] = a
    i = 0
    while i < len(cls):
        if cls[i] != "ET":
            i += 1
            continue
        j = i
        while j < len(cls) and cls[j] == "ET":
            j += 1
        if (i and cls[i - 1] == "EN") or (j < len(cls) and cls[j] == "EN"):
            cls[i:j] = ["EN"] * (j - i)
        i = j
    strong = sos
    for i, c in enumerate(cls):
        if c in ("ES", "ET", "CS"):
            cls[i] = "ON"
        elif c in ("L", "R"):
            strong = c
        elif c == "EN" and strong == "L":
            cls[i] = "L"


def _brackets(text: str, cls: list[str], base: str, sos: str) -> None:
    stack: list[tuple[str, int]] = []
    pairs: list[tuple[int, int]] = []
    for i, ch in enumerate(text):
        if cls[i] != "ON":
            continue
        if ch in OPENERS:
            stack.append((OPENERS[ch], i))
        elif ch in OPENERS.values():
            for k in range(len(stack) - 1, -1, -1):
                if stack[k][0] == ch:
                    pairs.append((stack[k][1], i))
                    del stack[k:]
                    break
    for a, b in sorted(pairs):
        inside = {_strong(c) for c in cls[a + 1:b]} - {None}
        if not inside:
            continue
        before = next((s for s in (_strong(c) for c in reversed(cls[:a])) if s), sos)
        to = before if base not in inside and before in inside else base
        for at in (a, b):
            cls[at] = to
            while at + 1 < len(cls) and unicodedata.bidirectional(text[at + 1]) == "NSM":
                at += 1
                cls[at] = to


def levels(text: str, rtl: bool) -> list[int]:
    base = "R" if rtl else "L"
    cls = [unicodedata.bidirectional(ch) or "L" for ch in text]
    cls = ["ON" if c in CONTROLS else c for c in cls]
    _weak(cls, base)
    _brackets(text, cls, base, base)
    i = 0
    while i < len(cls):
        if _strong(cls[i]):
            i += 1
            continue
        j = i
        while j < len(cls) and not _strong(cls[j]):
            j += 1
        a = _strong(cls[i - 1]) if i else base
        b = _strong(cls[j]) if j < len(cls) else base
        cls[i:j] = [a if a == b else base] * (j - i)
        i = j
    if rtl:
        return [1 if c == "R" else 2 for c in cls]
    return [0 if c == "L" else 1 if c == "R" else 2 for c in cls]


def order(levs: list[int]) -> list[int]:
    idx = list(range(len(levs)))
    for level in range(max(levs, default=0), 0, -1):
        i = 0
        while i < len(idx):
            if levs[idx[i]] < level:
                i += 1
                continue
            j = i
            while j < len(idx) and levs[idx[j]] >= level:
                j += 1
            idx[i:j] = reversed(idx[i:j])
            i = j
    return idx


def mirrored(text: str) -> str:
    return "".join(MIRROR.get(ch, ch) for ch in reversed(text))


def visual(text: str, rtl: bool | None = None) -> str:
    levs = levels(text, direction(text) == "rtl" if rtl is None else rtl)
    out, at = "", order(levs)
    i = 0
    while i < len(at):
        j = i
        while j < len(at) and levs[at[j]] == levs[at[i]] and abs(at[j] - at[i]) == j - i:
            j += 1
        piece = "".join(text[k] for k in sorted(at[i:j]))
        out += mirrored(piece) if levs[at[i]] % 2 else piece
        i = j
    return out


@lru_cache(maxsize=1)
def _forms() -> tuple[dict[str, dict[str, str]], dict[str, dict[str, str]]]:
    single: dict[str, dict[str, str]] = {}
    lam: dict[str, dict[str, str]] = {}
    for cp in (*range(0xFB50, 0xFBFF), *range(0xFE80, 0xFEFD)):
        kind, _, rest = unicodedata.decomposition(chr(cp)).partition(" ")
        if kind not in ("<isolated>", "<initial>", "<medial>", "<final>"):
            continue
        base = "".join(chr(int(x, 16)) for x in rest.split())
        if len(base) == 1:
            single.setdefault(base, {}).setdefault(kind[1:-1], chr(cp))
        elif len(base) == 2 and base[0] == "\u0644" and base[1] in "\u0622\u0623\u0625\u0627":
            lam.setdefault(base[1], {})[kind[1:-1]] = chr(cp)
    return single, lam


def shape(text: str, has=None) -> list[str]:
    """Each character's joined Arabic form, "" for the alef a lam-alef ligature swallowed; other text comes back as it is."""
    out = list(text)
    if not re.search("[\u0600-\u06ff]", text):
        return out
    has = has or (lambda ch: True)
    single, lam = _forms()
    at = [i for i, ch in enumerate(text) if unicodedata.category(ch) != "Mn"]

    def joins_next(ch: str) -> bool:
        return ch == "\u0640" or ch == "\u200d" or "initial" in single.get(ch, {})

    def joins_prev(ch: str) -> bool:
        return ch == "\u0640" or ch == "\u200d" or "final" in single.get(ch, {})

    skip = set()
    for k, i in enumerate(at):
        ch = text[i]
        if k in skip or ch not in single:
            continue
        before = text[at[k - 1]] if k else ""
        after = text[at[k + 1]] if k + 1 < len(at) else ""
        prev = bool(before) and joins_next(before) and joins_prev(ch) and (k - 1) not in skip
        if ch == "\u0644" and after in lam:
            lig = lam[after].get("final" if prev else "isolated", "")
            if lig and has(lig):
                out[i], out[at[k + 1]] = lig, ""
                skip.add(k + 1)
                continue
        nxt = bool(after) and joins_next(ch) and joins_prev(after)
        want = "medial" if prev and nxt else "final" if prev else "initial" if nxt else "isolated"
        form = single[ch].get(want, "")
        if form and has(form):
            out[i] = form
    return out


def unshape(text: str) -> str:
    return "".join(unicodedata.normalize("NFKC", ch) if "\ufb1d" <= ch <= "\ufdfb" or "\ufe70" <= ch <= "\ufefc" else ch for ch in text)


CJK = "\u2e80-\u2fdf\u3005-\u3007\u3040-\u30ff\u3100-\u312f\u3190-\u31ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uff66-\uff9f\U00020000-\U0003ffff"
OPEN = "\\(\\[\\{\u300c\u300e\u3010\u3014\u3016\u3018\u3008\u300a\uff08\uff3b\uff5b\u201c\u2018"
CLOSE = "\u3001\u3002\uff0c\uff0e\uff1a\uff1b\uff01\uff1f\u300d\u300f\u3011\u3015\u3017\u3019\u3009\u300b\uff09\uff3d\uff5d\u201d\u2019\u30fc\u3005\u3041\u3043\u3045\u3047\u3049\u3063\u3083\u3085\u3087\u30a1\u30a3\u30a5\u30a7\u30a9\u30c3\u30e3\u30e5\u30e7\u30fb\u2026,.;:!?%\\)\\]\\}"
THAI = "\u0e00-\u0eff"
_BREAK = re.compile(f"[{OPEN}]*(?:[{CJK}](?:[\u3099\u309a\ufe00-\ufe0f])*|[\u0e40-\u0e44\u0ec0-\u0ec4]?[{THAI}][\u0e30-\u0e3a\u0e45-\u0e4e\u0eb0-\u0ebc\u0ec8-\u0ecd]*|[^\\s{CJK}{THAI}{OPEN}]+)[{CLOSE}]*|[{OPEN}]+")
_NEEDS = re.compile(f"[{CJK}{THAI}]")


def breakable(piece: str) -> list[str]:
    """A run without spaces cut where a line may end: between Chinese, Japanese and Thai characters, keeping closing marks
    off the start of a line and opening ones off its end."""
    if not _NEEDS.search(piece):
        return [piece]
    out, at = [], 0
    for m in _BREAK.finditer(piece):
        if m.start() > at:
            out.append(piece[at:m.start()])
        out.append(m.group())
        at = m.end()
    if at < len(piece):
        out.append(piece[at:])
    return [x for x in out if x]
