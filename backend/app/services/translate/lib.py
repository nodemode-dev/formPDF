import importlib
import importlib.util
import threading
from pathlib import Path

from app.core import config, vendored
from app.services.pdf import fontkit

HEAVY = ("ctranslate2", "sentencepiece")
HOW = "Run ./formpdf install (formpdf.bat install on Windows)."
_lock = threading.RLock()
_open: dict[str, object] = {}

vendored.add("formtranslate")


class Unavailable(RuntimeError):
    pass


def part(name: str):
    try:
        return importlib.import_module(f"formtranslate.{name}")
    except ImportError as err:
        raise Unavailable(f"Translation is not in this copy of formpdf: the formtranslate library is missing ({err}). {HOW}") from None


def present() -> bool:
    try:
        part("engine")
        return True
    except Unavailable:
        return False


def home() -> Path:
    p = config.data_dir() / "Translation"
    p.mkdir(parents=True, exist_ok=True)
    return p


def memory():
    return _store("memory", "Memory")


def terms():
    return _store("terms", "Terms")


def _store(kind: str, name: str):
    with _lock:
        path = str(home() / f"{kind}.sqlite")
        found = _open.get(path)
        if found is None:
            found = _open[path] = getattr(part(kind), name)(path)
        return found


def close() -> None:
    with _lock:
        for one in _open.values():
            try:
                one.close()
            except Exception:
                pass
        _open.clear()


def missing() -> list[str]:
    return [m for m in HEAVY if importlib.util.find_spec(m) is None]


def languages() -> list[dict]:
    rows = [{**row, "id": str(row.get("id") or row.get("code") or "")} for row in _rows(part("engine").languages(), "id")]
    return [{**row, "rtl": is_rtl(row["id"])} for row in rows]


def models() -> list[dict]:
    return _rows(part("engine").models(home()), "id")


def _rows(got, key: str) -> list[dict]:
    if isinstance(got, dict):
        inner = next((v for v in got.values() if isinstance(v, list)), None)
        if inner is not None:
            got = inner
        else:
            return [{key: k, **(v if isinstance(v, dict) else {"name": v})} for k, v in got.items()]
    return [dict(row) if isinstance(row, dict) else {key: row} for row in got]


def is_rtl(tag: str) -> bool:
    return part("exchange").direction(tag) == "rtl"


def base(tag: str) -> str:
    return str(tag or "").strip().replace("_", "-").split("-")[0].lower()


def tag(value, field: str) -> str:
    text = str(value or "").strip().replace("_", "-")
    known = {str(r["id"]).lower() for r in languages()}
    if text.lower() not in known and base(text) not in known:
        raise ValueError(f"{field} {value!r} is not a language formpdf can translate. GET /api/translate/languages lists them." if text else f"Say which language to translate {'from' if field == 'src' else 'to'}.")
    return part("exchange").tag_form(text)


def machine() -> dict:
    """Whether a model can translate here and now, and if not, why, in one sentence."""
    if config.is_android():
        gone = missing()
        if gone:
            return {"ready": False, "why": "Machine translation does not run on Android: its runtime has no Android build. The memory, terms, your own edits, checks, exchange files and the translated copy all work."}
    gone = missing()
    if gone:
        return {"ready": False, "why": f"Machine translation needs {' and '.join(gone)}, which are not installed. {HOW} Everything else works."}
    if not any(m.get("installed") for m in models()):
        return {"ready": False, "why": "No translation model is installed. Install one from the list of models; everything else works without it."}
    return {"ready": True, "why": ""}


def status() -> dict:
    if not present():
        try:
            part("engine")
        except Unavailable as err:
            return {"available": False, "why": str(err), "machine": {"ready": False, "why": str(err)}, "models": [], "memory": 0, "terms": 0, "shaping": fontkit.shapes()}
    mem, trm = memory(), terms()
    engine = part("engine")
    return {"available": True, "why": "", "machine": machine(), "models": [m["id"] for m in models() if m.get("installed")],
            "memory": _count(mem), "terms": _count(trm), "shaping": fontkit.shapes(), "library": getattr(importlib.import_module("formtranslate"), "__version__", ""),
            "pairs": engine.pairs(home()) if hasattr(engine, "pairs") else None}


def _count(store) -> int:
    try:
        return len(store)
    except TypeError:
        return 0
