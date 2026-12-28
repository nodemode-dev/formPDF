from app.services.pdf import bidi, fontkit

from . import lib

ARABIC = ("Noto Sans Arabic", "Noto Naskh Arabic", "Geeza Pro", "Segoe UI", "Arial", "Tahoma", "DejaVu Sans", "Times New Roman")
CHOICES = {
    "ja": ("Noto Sans CJK JP", "Noto Sans JP", "Hiragino Sans", "Hiragino Kaku Gothic ProN", "Yu Gothic", "Meiryo", "MS Gothic", "IPAexGothic", "TakaoGothic"),
    "zh": ("Noto Sans CJK SC", "Noto Sans SC", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", "SimHei", "SimSun", "WenQuanYi Zen Hei"),
    "zh-hant": ("Noto Sans CJK TC", "Noto Sans TC", "PingFang TC", "Microsoft JhengHei", "MingLiU"),
    "ko": ("Noto Sans CJK KR", "Noto Sans KR", "Apple SD Gothic Neo", "Malgun Gothic", "NanumGothic"),
    "ar": ARABIC, "fa": ARABIC, "ur": ARABIC, "ps": ARABIC, "sd": ARABIC,
    "he": ("Noto Sans Hebrew", "Arial Hebrew", "Arial", "Segoe UI", "David", "DejaVu Sans"),
    "yi": ("Noto Sans Hebrew", "Arial Hebrew", "Arial", "Segoe UI", "DejaVu Sans"),
    "th": ("Noto Sans Thai", "Thonburi", "Leelawadee UI", "Tahoma", "Loma", "Garuda"),
    "hi": ("Noto Sans Devanagari", "Kohinoor Devanagari", "Nirmala UI", "Mangal", "Lohit Devanagari"),
    "mr": ("Noto Sans Devanagari", "Kohinoor Devanagari", "Nirmala UI", "Mangal", "Lohit Devanagari"),
    "ne": ("Noto Sans Devanagari", "Kohinoor Devanagari", "Nirmala UI", "Mangal", "Lohit Devanagari"),
    "bn": ("Noto Sans Bengali", "Kohinoor Bangla", "Nirmala UI", "Lohit Bengali"),
}
SERIF = {
    "ja": ("Noto Serif CJK JP", "Hiragino Mincho ProN", "Yu Mincho", "MS Mincho", "IPAexMincho"),
    "zh": ("Noto Serif CJK SC", "Songti SC", "SimSun"), "zh-hant": ("Noto Serif CJK TC", "Songti TC", "MingLiU"),
    "ko": ("Noto Serif CJK KR", "AppleMyungjo", "Batang", "NanumMyeongjo"),
    "he": ("Noto Serif Hebrew", "Times New Roman", "DejaVu Serif"), "ar": ("Noto Naskh Arabic", "Times New Roman"),
    "th": ("Noto Serif Thai", "Norasi"), "hi": ("Noto Serif Devanagari",), "bn": ("Noto Serif Bengali",),
}
GET = {"ja": "Noto Sans CJK JP", "zh": "Noto Sans CJK SC", "zh-hant": "Noto Sans CJK TC", "ko": "Noto Sans CJK KR"}
SHAPED = {"hi", "mr", "ne", "sa", "bn", "as", "pa", "gu", "or", "ta", "te", "kn", "ml", "si", "km", "my", "bo", "lo"}
EXTRA = "\u2013\u2014\u2026"


def script(tag: str) -> str:
    low = tag.lower()
    if low.startswith("zh") and any(x in low for x in ("hant", "-tw", "-hk", "-mo")):
        return "zh-hant"
    return lib.base(tag)


def drawn(text: str) -> str:
    return "".join(dict.fromkeys(ch for ch in text if not ch.isspace() and ch not in EXTRA and ch >= " " and ch not in "\u200b\u200c\u200d\u200e\u200f\u00ad"))


def _covers(chars: str, family: str) -> bool:
    kit = [family, *fontkit.FAMILIES]
    return all(any(fontkit.covers(ch, f) for f in kit) for ch in chars)


def choose(kind: str, tag: str, text: str) -> str:
    """The family that draws this text in place of the kit family `kind`: the kit's own when it can, else an installed one."""
    chars = drawn(text)
    if all(fontkit.covers(ch, kind) for ch in chars):
        return kind
    if _covers(chars, kind) and not bidi.has_rtl(text) and not bidi.COMPLEX.search(text):
        return kind
    lang = script(tag)
    have = fontkit.system_families()
    order = [*(SERIF.get(lang, ()) if kind == "serif" else ()), *CHOICES.get(lang, ())]
    joined = drawn("".join(bidi.shape(text[:20000]))) if bidi.has_rtl(text) else ""
    named = [fontkit.SYS + n for n in order if n in have]
    for want in filter(None, (joined, chars)):
        for fam in named:
            if _covers(want, fam):
                return fam
    rare = "".join(ch for ch in chars if ch.isalpha() and not any(fontkit.covers(ch, f) for f in fontkit.FAMILIES))
    if rare:
        def share(fam: str) -> int:
            return sum(fontkit.covers(ch, fam) for ch in rare)

        ranked = max(named, key=share, default=None)
        if ranked is not None and share(ranked) >= 0.98 * len(rare):
            return ranked
        for name in have:
            if share(fontkit.SYS + name) == len(rare):
                return fontkit.SYS + name
        if ranked is not None and share(ranked) > 0.5 * len(rare):
            return ranked
        raise ValueError(f"No font on this computer can draw {_language(tag)}. Install {GET.get(lang) or (CHOICES.get(lang) or ('one that covers it',))[0]}, then make the copy again.")
    return kind


def draws(text: str, family: str, bold: bool, italic: bool) -> bool:
    if (bold, italic) == (False, False):
        return True
    if (bold, italic) not in fontkit.system_families()[family[len(fontkit.SYS):]]:
        return False
    return all(fontkit.covers(ch, family, bold, italic) for ch in drawn(text) if fontkit.covers(ch, family))


def lacking(text: str, family: str) -> str:
    return "".join(ch for ch in drawn(text) if not any(fontkit.covers(ch, f) for f in (family, *fontkit.FAMILIES)))


def _language(tag: str) -> str:
    row = next((r for r in lib.languages() if str(r["id"]).lower() in (tag.lower(), lib.base(tag))), None)
    return str((row or {}).get("name") or tag)


def ready(tag: str) -> str:
    """Why a translated copy cannot be laid out in this language here, or nothing."""
    if lib.base(tag) in SHAPED and not fontkit.shapes():
        return f"{_language(tag)} letters change shape with their neighbours, and the part that shapes them (uharfbuzz) is not installed. {lib.HOW}"
    return ""
