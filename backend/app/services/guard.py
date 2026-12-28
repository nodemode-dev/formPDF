import hashlib
import json
from pathlib import Path

from app.services import providers
from app.services.pdf import docs


def keep_protection(doc_id: str, prot: dict) -> None:
    docs.update_meta(doc_id, protect={"sealed": providers.seal(json.dumps(prot))})


def protection(doc_id: str) -> dict:
    prot = docs.meta(doc_id).get("protect")
    if not prot:
        return {}
    token = prot.get("sealed")
    if not token:
        keep_protection(doc_id, prot)
        return prot
    plain = providers.unseal(token)
    if not plain:
        raise ValueError("The stored password of this PDF could not be read. Use Protect to set it again.")
    return json.loads(plain)


def passwords(doc_id: str) -> list[str]:
    try:
        prot = protection(doc_id)
    except ValueError:
        return []
    return [p for p in (prot.get("owner"), prot.get("password")) if p]


def _stamp(path: Path) -> str:
    with path.open("rb") as fh:
        return hashlib.file_digest(fh, "sha256").hexdigest()


def saw(doc_id: str, path: Path) -> None:
    root = docs.meta(doc_id).get("root") or doc_id
    try:
        path = path.resolve()
        seen = {**(docs.meta(root).get("seen") or {}), str(path): _stamp(path)}
    except OSError:
        return
    docs.update_meta(root, seen=seen)


def changed_elsewhere(doc_id: str, path: Path) -> bool:
    root = docs.meta(doc_id).get("root") or doc_id
    path = path.resolve()
    mark = (docs.meta(root).get("seen") or {}).get(str(path))
    return bool(mark) and path.is_file() and _stamp(path) != mark


def encrypted(path: Path) -> bool:
    from pypdf import PdfReader

    try:
        with path.open("rb") as fh:
            return PdfReader(fh).is_encrypted
    except Exception:
        return False


def save_question(doc_id: str, src: Path, dest: Path) -> str:
    if not dest.is_file():
        return ""
    said = []
    if changed_elsewhere(doc_id, dest):
        said.append(f"{dest.name} was changed outside formpdf since you opened it.")
    if encrypted(dest) and not encrypted(src):
        said.append(f"{dest.name} is protected, and saving replaces it with a copy that has no password or restrictions.")
    return " ".join(said)
