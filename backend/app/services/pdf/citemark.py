import re

ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
STYLE = re.compile(r"[A-Za-z0-9._-]{1,120}")
LOCALE = re.compile(r"[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8}){0,2}")
MAX_IDS = 50


def locators(v) -> dict:
    out = {}
    for key, val in (v.items() if isinstance(v, dict) else ()):
        label, text = (val.get("label"), val.get("locator")) if isinstance(val, dict) else ("page", val)
        text = str(text if text is not None else "").strip()[:80]
        if ID.fullmatch(str(key)) and text:
            out[str(key)] = {"locator": text, "label": label if isinstance(label, str) and re.fullmatch(r"[a-z-]{1,24}", label) else "page"}
    return out


def clean(v) -> dict | None:
    if not isinstance(v, dict) or not ID.fullmatch(str(v.get("id") or "")):
        return None
    ids = [str(i) for i in (v.get("ids") if isinstance(v.get("ids"), list) else [])[:MAX_IDS] if ID.fullmatch(str(i))]
    bib = v.get("kind") == "bib"
    if not ids and not bib:
        return None
    out = {"id": str(v["id"]), "kind": "bib" if bib else "cite", "ids": ids,
           "style": v["style"] if STYLE.fullmatch(str(v.get("style") or "")) else "apa",
           "locale": v["locale"] if LOCALE.fullmatch(str(v.get("locale") or "")) else "en-US"}
    where = {k: x for k, x in locators(v.get("locators")).items() if k in ids}
    if where and not bib:
        out["locators"] = where
    if bib and v.get("only"):
        out["only"] = True
    return out
