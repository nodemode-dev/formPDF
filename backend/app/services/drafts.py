import json
import os
import re
import time
from pathlib import Path

from app.services import guard, providers
from app.services.pdf import docs

SLOT_RE = re.compile(r"[a-z0-9]{8,32}")
NAME_RE = re.compile(r"pdf_[a-z0-9]{10}\.[a-z0-9]{8,32}")
LIMIT = 64 * 1024 * 1024


def _dir() -> Path:
    return docs.root() / "drafts"


def _key(doc_id: str) -> str:
    docs.path_of(doc_id)
    return docs.meta(doc_id).get("root") or doc_id


def _protected(doc_id: str, key: str) -> bool:
    if docs.meta(doc_id).get("protect"):
        return True
    try:
        return guard.encrypted(docs.path_of(key))
    except docs.NotFound:
        return False


def _read(path: Path) -> dict | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        docs.path_of(data["id"])
        if "sealed" in data:
            data["work"] = json.loads(providers.unseal(data.pop("sealed")))
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return data if isinstance(data.get("work"), dict) else None


def keep(doc_id: str, slot: str, work: dict) -> str:
    if not SLOT_RE.fullmatch(slot):
        raise ValueError("That draft name is not valid")
    key = _key(doc_id)
    body = json.dumps(work)
    if len(body) > LIMIT:
        raise ValueError("The unapplied changes are too large to keep a draft of")
    held = {"sealed": providers.seal(body)} if _protected(doc_id, key) else {"work": work}
    folder = _dir()
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    name = f"{key}.{slot}"
    tmp = folder / f"{name}.tmp"
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as out:
        json.dump({"id": doc_id, "path": docs.meta(doc_id).get("path"), "at": time.time(), **held}, out)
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
