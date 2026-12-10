import asyncio
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from app.core import window_key
from app.services import connect, netdocs
from app.services.connect import ConnectError
from app.services.pdf import docs

router = APIRouter(prefix="/api", tags=["connect"])


class SignIn(BaseModel):
    region: str | None = None


class NdOpen(BaseModel):
    id: str


class NdSave(BaseModel):
    doc: str
    note: str = ""


class NdUpload(BaseModel):
    doc: str
    destination: str


def _run(fn, *args, **kw):
    try:
        return fn(*args, **kw)
    except ConnectError as e:
        raise HTTPException(e.status, str(e)) from None


async def _off(fn, *args, **kw):
    try:
        return await asyncio.to_thread(fn, *args, **kw)
    except ConnectError as e:
        raise HTTPException(e.status, str(e)) from None


def _working(doc_id: str) -> tuple[Path, dict]:
    try:
        return docs.path_of(doc_id), docs.meta(doc_id)
    except docs.NotFound:
        raise HTTPException(404, "That PDF is no longer open; open it again") from None


@router.get("/connect/{service}/status")
def connect_status(service: str, request: Request) -> dict:
    window_key.require(request)
    return _run(connect.status, service)


@router.post("/connect/{service}/signin")
def connect_signin(service: str, body: SignIn) -> dict:
    extra = {"region": body.region} if body.region else {}
    return _run(connect.begin, service, extra)


@router.get("/connect/signin/{state}")
def connect_progress(state: str, request: Request) -> dict:
    window_key.require(request)
    return connect.progress(state)


@router.post("/connect/signin/{state}/cancel")
def connect_cancel(state: str) -> dict:
    connect.cancel(state)
    return {"ok": True}


@router.post("/connect/{service}/signout")
def connect_signout(service: str) -> dict:
    _run(connect.sign_out, service)
    return {"ok": True}


@router.get("/netdocs/regions")
def nd_regions() -> dict:
    return {"regions": [{"id": k, "name": v[0]} for k, v in netdocs.REGIONS.items()]}


@router.get("/netdocs/cabinets")
async def nd_cabinets(request: Request) -> dict:
    window_key.require(request)
    return {"cabinets": await _off(netdocs.cabinets)}


@router.get("/netdocs/search")
async def nd_search(request: Request, cabinet: str = "", q: str = "") -> dict:
    window_key.require(request)
    return {"items": await _off(netdocs.search, cabinet, q)}


@router.post("/netdocs/fetch")
async def nd_fetch(body: NdOpen) -> dict:
    path, entry = await _off(netdocs.download, body.id)
    return {"path": str(path), "netdocs": entry}


@router.get("/netdocs/link")
def nd_link(request: Request, doc: str) -> dict:
    window_key.require(request)
    _src, meta = _working(doc)
    where = meta.get("path") or ""
    return {"linked": netdocs.linked(where), "echo": netdocs.echo(where), "signedIn": connect.status(netdocs.NAME)["signedIn"]}


@router.post("/netdocs/save")
async def nd_save(body: NdSave) -> dict:
    src, meta = _working(body.doc)
    where = meta.get("path") or ""
    link = netdocs.linked(where)
    seen = netdocs.echo(where)
    data = await asyncio.to_thread(src.read_bytes)
    if link:
        done = await _off(netdocs.new_version, link["id"], data, body.note)
        await asyncio.to_thread(netdocs.copy_local, src, where)
        docs.update_meta(body.doc, saved=where)
        return {"how": "version", **done, "name": link.get("name") or meta.get("name")}
    if seen.get("echo"):
        await asyncio.to_thread(netdocs.copy_local, src, where)
        docs.update_meta(body.doc, saved=where)
        if not seen.get("id"):
            return {"how": "echo", "id": ""}
        done = await _off(netdocs.check_in, seen["id"], Path(where).name, data)
        return {"how": "checkin", **done}
    raise HTTPException(409, "This PDF did not come from NetDocuments. Choose a cabinet to add it there.")


@router.post("/netdocs/upload")
async def nd_upload(body: NdUpload) -> dict:
    src, meta = _working(body.doc)
    name = meta.get("name") or "document.pdf"
    data = await asyncio.to_thread(src.read_bytes)
    done = await _off(netdocs.upload, body.destination, name, data)
    if done.get("id"):
        where = meta.get("path") or ""
        if not where:
            where = str(await asyncio.to_thread(netdocs.place_copy, src, done["id"], done.get("name") or name))
            docs.update_meta(body.doc, path=where, saved=where)
        netdocs.link_new(where, done["id"], done.get("name") or name)
    return {"how": "new", **done}
