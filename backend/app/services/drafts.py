import json
import re
import time
from pathlib import Path

from app.services.pdf import docs

SLOT_RE = re.compile(r"[a-z0-9]{8,32}")
NAME_RE = re.compile(r"pdf_[a-z0-9]{10}\.[a-z0-9]{8,32}")
LIMIT = 64 * 1024 * 1024


def _dir() -> Path:
    return docs.root() / "drafts"


def _key(doc_id: str) -> str:
    docs.path_of(doc_id)
    return docs.meta(doc_id).get("root") or doc_id


def _read(path: Path) -> dict | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        docs.path_of(data["id"])
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return data if isinstance(data.get("work"), dict) else None


def keep(doc_id: str, slot: str, work: dict) -> str:
    if not SLOT_RE.fullmatch(slot):
        raise ValueError("That draft name is not valid")
    key = _key(doc_id)
    text = json.dumps({"id": doc_id, "path": docs.meta(doc_id).get("path"), "at": time.time(), "work": work})
    if len(text) > LIMIT:
        raise ValueError("The unapplied changes are too large to keep a draft of")
    folder = _dir()
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{key}.{slot}"
    tmp = folder / f"{name}.tmp"
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(folder / f"{name}.json")
    return name


def find(doc_id: str, slot: str) -> dict | None:
    key = _key(doc_id)
    path = docs.meta(doc_id).get("path")
    found = []
    for file in _dir().glob("*.json"):
        name = file.stem
        if not NAME_RE.fullmatch(name) or name.endswith(f".{slot}"):
            continue
        data = _read(file)
        if data and (name.startswith(f"{key}.") or (path and data.get("path") == path)):
            found.append({**data, "name": name})
    return max(found, key=lambda d: d.get("at") or 0, default=None)


def drop(name: str) -> None:
    if NAME_RE.fullmatch(name):
        (_dir() / f"{name}.json").unlink(missing_ok=True)
