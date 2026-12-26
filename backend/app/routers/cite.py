import asyncio
import hashlib
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from app.core import window_key
from app.services import formcite
from app.services.formcite import CiteError
from app.services.pdf import cites, core, docs

router = APIRouter(prefix="/api/cite", tags=["cite"])
EMPTY = ("", "untitled", "anonymous", "(anonymous)", "unknown", "user", "admin")


class Pair(BaseModel):
    write: bool = True


class Doc(BaseModel):
    doc: str


class Preview(BaseModel):
    doc: str = ""
    ids: list[str]
    locators: dict = {}
    style: str = ""
    locale: str = ""
    page: int | None = None
    y: float | None = None
    item: str | None = None


async def _off(fn, *args, **kw):
    try:
        return await asyncio.to_thread(fn, *args, **kw)
    except CiteError as e:
        raise HTTPException(e.status, str(e)) from None
    except core.Locked as e:
        raise HTTPException(409, str(e)) from None
    except docs.NotFound:
        raise HTTPException(404, "That PDF is no longer in the library") from None
    except ValueError as e:
        raise HTTPException(400, str(e)) from None


def _passwords(doc_id: str) -> list[str]:
    prot = docs.meta(doc_id).get("protect") or {}
    return [p for p in (prot.get("owner"), prot.get("password")) if p]


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _about(doc_id: str) -> dict:
    path, meta, pw = docs.path_of(doc_id), docs.meta(doc_id), _passwords(doc_id)
    info = core.info(path, pw)
    try:
        words = "\n".join(p["text"] for p in core.extract_text(path, "1" if info["pages"] < 2 else "1-2", pw))
    except Exception:
        words = ""
    kind, ident = formcite.identifier("\n".join([str(info.get(k) or "") for k in ("subject", "keywords", "title")] + [words]))
    files = {path}
    for other in (docs.root() / f"{meta.get('root')}.pdf", Path(meta["path"]) if meta.get("path") else None):
        if other is not None and other.is_file():
            files.add(other)
    title, author = (v if str(v or "").strip().lower() not in EMPTY else "" for v in (info.get("title"), info.get("author")))
    return {"title": title or Path(meta.get("name") or "").stem, "author": author, "sha256": [_sha(f) for f in files],
            **({kind: ident} if kind else {})}


@router.get("/status")
async def status(request: Request) -> dict:
    window_key.require(request)
    return await _off(formcite.status)


@router.post("/pair")
async def pair(body: Pair) -> dict:
    return await _off(formcite.pair, body.write)


@router.get("/pair")
async def pair_state(request: Request) -> dict:
    window_key.require(request)
    return await _off(formcite.poll)


@router.post("/pair/cancel")
def pair_cancel() -> dict:
    formcite.stop_waiting()
    return {"ok": True}


@router.post("/unpair")
async def unpair() -> dict:
    await _off(formcite.forget)
    return {"ok": True}


@router.get("/search")
async def search(request: Request, q: str = "", limit: int = 25) -> dict:
    window_key.require(request)
    return {"items": await _off(formcite.search, q, max(1, min(100, limit)))}


@router.get("/styles")
async def styles(request: Request) -> dict:
    window_key.require(request)
    return await _off(formcite.styles)


@router.post("/preview")
async def preview(body: Preview) -> dict:
    path = await _off(docs.path_of, body.doc) if body.doc else None
    return await _off(cites.preview, path, body.model_dump(), _passwords(body.doc) if body.doc else [])


@router.get("/spans")
async def spans(request: Request, doc: str) -> dict:
    window_key.require(request)
    rows = await _off(cites.spans, await _off(docs.path_of, doc), _passwords(doc))
    return {"doc": doc, "spans": rows, **cites.look(rows)}


@router.get("/library")
async def library(request: Request, doc: str) -> dict:
    window_key.require(request)
    return {"found": await _off(lambda: formcite.find(_about(doc)))}


@router.post("/library")
async def library_add(body: Doc) -> dict:
    return await _off(lambda: formcite.add(_about(body.doc)))
