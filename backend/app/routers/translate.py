import asyncio
import io
import tempfile
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask
from starlette.datastructures import UploadFile

from app.routers.pdf import _path, _pw, _reprotect
from app.services import pdf as pdfsvc
from app.services.pdf import docs
from app.services.translate import agent, build, jobs, lib, projects, segments, termbase  # noqa: F401

router = APIRouter(prefix="/translate")
MAX_FILE = 1024 * 1024 * 1024
QUICK_PAGES = 40


async def _run(fn, *args, **kw):
    try:
        return await asyncio.to_thread(fn, *args, **kw)
    except HTTPException:
        raise
    except lib.Unavailable as err:
        raise HTTPException(503, str(err)) from None
    except pdfsvc.Locked as err:
        raise HTTPException(409, str(err)) from None
    except projects.Locked as err:
        raise HTTPException(409, str(err)) from None
    except docs.NotFound:
        raise HTTPException(404, "That PDF is no longer in the library") from None
    except projects.NotFound as err:
        raise HTTPException(404, f"There is no translation project or segment {err.args[0] if err.args else ''}".strip()) from None
    except KeyError as err:
        raise HTTPException(404, f"There is nothing called {err.args[0] if err.args else ''} here".strip()) from None
    except ValueError as err:
        raise HTTPException(400, str(err)) from None
    except RuntimeError as err:
        raise HTTPException(409, str(err)) from None
    except OSError as err:
        raise HTTPException(500, f"The file could not be written: {err.strerror or err}") from None


def _attachment(name: str) -> dict:
    safe = name.replace('"', "'").encode("latin-1", "replace").decode("latin-1")
    return {"Content-Disposition": f"attachment; filename=\"{safe}\"; filename*=UTF-8''{quote(name)}"}


async def _sent(request: Request) -> tuple[object, str]:
    """The file a call carries: the first file of a form, or the body itself."""
    if request.headers.get("content-type", "").startswith("multipart/form-data"):
        form = await request.form()
        found = next((v for v in form.values() if isinstance(v, UploadFile)), None)
        if found is None:
            raise HTTPException(400, "Send the file as form data")
        if (found.size or 0) > MAX_FILE:
            raise HTTPException(413, f"{found.filename} is larger than 1 GB")
        return found.file, found.filename or ""
    spool = tempfile.SpooledTemporaryFile(max_size=8 * 1024 * 1024)
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > MAX_FILE:
            spool.close()
            raise HTTPException(413, "The file is larger than 1 GB")
        spool.write(chunk)
    if not size:
        raise HTTPException(400, "Send the file")
    spool.seek(0)
    return spool, request.query_params.get("name") or ""


async def _project(pid: str) -> dict:
    return await _run(projects.get, pid)


@router.get("/status")
async def status() -> dict:
    return await _run(lib.status)


@router.get("/languages")
async def languages() -> dict:
    return {"languages": await _run(lib.languages)}


@router.get("/models")
async def models() -> dict:
    return {"models": await _run(lib.models), "machine": await _run(lib.machine)}


def _known_model(model_id: str) -> dict:
    found = next((m for m in lib.models() if m["id"] == model_id), None)
    if found is None:
        raise KeyError(model_id)
    return found


@router.post("/models/{model_id}/install")
async def install(model_id: str) -> dict:
    await _run(_known_model, model_id)
    engine = await _run(lib.part, "engine")
    return jobs.start("install", lambda job: engine.install(model_id, lib.home(), lambda done, total: job.progress(done, total, "Downloading"), job.cancelled), model=model_id)


@router.delete("/models/{model_id}")
async def uninstall(model_id: str) -> dict:
    await _run(_known_model, model_id)
    engine = await _run(lib.part, "engine")
    return await _run(engine.remove, model_id, lib.home())


@router.get("/jobs")
def job_list() -> dict:
    return {"jobs": jobs.listing()}


@router.get("/jobs/{job_id}")
def job(job_id: str) -> dict:
    found = jobs.get(job_id)
    if found is None:
        raise HTTPException(404, "That job is no longer known; the engine may have restarted")
    return found.entry()


@router.delete("/jobs/{job_id}")
def stop(job_id: str) -> dict:
    found = jobs.cancel(job_id)
    if found is None:
        raise HTTPException(404, "That job is no longer known; the engine may have restarted")
    return found


@router.get("/projects")
async def project_list(doc: str = "") -> dict:
    return {"projects": await _run(lambda: [projects.public(p) for p in projects.everything(doc or None)])}


@router.post("/projects")
async def create(body: dict) -> dict:
    doc = str(body.get("doc") or "")
    path, pw = _path(doc), _pw(doc)
    tgt = await _run(lib.tag, body.get("tgt"), "tgt")
    pages = await _run(pdfsvc.page_count, path, pw)
    name = docs.meta(doc).get("name") or f"{doc}.pdf"

    def work(job) -> dict:
        return {"project": projects.public(projects.make(path, body.get("src"), tgt, name=name, doc=doc, passwords=pw, model=str(body.get("model") or ""),
                                                         progress=lambda done, total: job.progress(done, total, "Reading the text"), cancelled=job.cancelled))}

    if pages <= QUICK_PAGES:
        return (await _run(work, jobs.Quiet()))["project"]
    return jobs.start("read", work, doc=doc, tgt=tgt)


@router.get("/projects/{pid}")
async def project(pid: str) -> dict:
    return await _run(lambda: projects.public(projects.get(pid)))


@router.delete("/projects/{pid}")
async def drop(pid: str) -> dict:
    await _run(projects.remove, pid)
    return {"ok": True}


@router.get("/projects/{pid}/segments")
async def segment_list(pid: str, request: Request, count: int = 200, state: str = "", page: int = 0, text: str = "") -> dict:
    try:
        start = int(request.query_params.get("from") or 0)
    except ValueError:
        raise HTTPException(400, "from is a number") from None
    p = await _project(pid)
    return await _run(projects.window, p, start, count, state or None, page or None, text or None)


@router.patch("/projects/{pid}/segments/{sid}")
async def edit(pid: str, sid: str, body: dict) -> dict:
    p = await _project(pid)
    return await _run(projects.patch, p, sid, body, spread=body.get("spread") is not False)


@router.post("/projects/{pid}/segments/{sid}/suggest")
async def suggest(pid: str, sid: str) -> dict:
    p = await _project(pid)
    return await _run(projects.suggest, p, sid)


@router.post("/projects/{pid}/pretranslate")
async def pretranslate(pid: str, body: dict | None = None) -> dict:
    p, body = await _project(pid), body or {}
    try:
        floor = max(0.5, min(1.0, float(body.get("floor") or projects.FUZZY)))
    except (TypeError, ValueError):
        raise HTTPException(400, "floor is a number from 0.5 to 1") from None
    only = [str(s) for s in body["segments"]] if isinstance(body.get("segments"), list) else None
    return jobs.start("pretranslate", lambda job: projects.pretranslate(p, job, memory=body.get("memory") is not False, machine=body.get("machine") is not False, floor=floor,
                                                                        overwrite=bool(body.get("overwrite")), only=only), project=pid)


@router.post("/projects/{pid}/check")
async def check(pid: str) -> dict:
    p = await _project(pid)
    return await _run(projects.check, p)


@router.post("/projects/{pid}/build")
async def make_copy(pid: str, body: dict | None = None) -> dict:
    p, body = await _project(pid), body or {}
    try:
        shrink = float(body.get("shrink") or build.SHRINK)
    except (TypeError, ValueError):
        raise HTTPException(400, "shrink is the smallest text size allowed, as a share from 0.5 to 1") from None
    doc = str(p.get("doc") or "")
    src, pw = _path(doc), _pw(doc)

    def work(job) -> dict:
        new_id, out = docs.target(f"{Path(p['name']).stem}.{p['tgt']}.pdf")
        try:
            got = build.build(p, src, out, passwords=pw, shrink=shrink, progress=lambda done, total: job.progress(done, total, "Laying out the pages"), cancelled=job.cancelled)
            _reprotect(doc, new_id)
        except BaseException:
            docs.discard(new_id)
            raise
        docs.update_meta(new_id, translationOf=doc, translation=pid)
        name = docs.meta(new_id)["name"]
        docs.remember(new_id, got["pages"])
        p["built"] = {"doc": new_id, "name": name, "misfits": len(got["misfits"]),
                      **{k: got[k] for k in ("untranslated", "kept", "signaturesLeftOut", "missing", "notes")}}
        projects.save(p)
        return {"id": new_id, "doc": new_id, "name": name, **got}

    return jobs.start("build", work, project=pid)


@router.get("/projects/{pid}/xliff")
async def xliff(pid: str) -> Response:
    p = await _project(pid)
    data = await _run(projects.to_xliff, p)
    return Response(data, media_type="application/xliff+xml", headers=_attachment(f"{Path(p['name']).stem}.{p['src']}-{p['tgt']}.xlf"))


@router.post("/projects/{pid}/xliff")
async def xliff_in(pid: str, request: Request) -> dict:
    p = await _project(pid)
    data, _ = await _sent(request)
    return await _run(projects.from_xliff, p, data.read(65 * 1024 * 1024))


@router.get("/memory/lookup")
async def lookup(src: str, tgt: str, text: str, limit: int = 5, floor: float = 0.7, before: str | None = None, after: str | None = None) -> dict:
    found = await _run(lambda: lib.memory().lookup(text, src, tgt, limit=max(1, min(50, limit)), floor=floor, before=before, after=after))
    return {"matches": [{**m, "target": segments.own_codes(m["target"], text)} for m in found]}


async def _file(write, name: str, kind: str) -> FileResponse:
    with tempfile.NamedTemporaryFile(prefix=".out-", dir=lib.home(), delete=False) as made:
        path = Path(made.name)
    try:
        await _run(write, str(path))
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    return FileResponse(path, media_type=kind, headers=_attachment(name), background=BackgroundTask(path.unlink, missing_ok=True))


@router.get("/memory/tmx")
async def tmx(src: str = "", tgt: str = "") -> FileResponse:
    name = f"memory{'.' + src + '-' + tgt if src and tgt else ''}.tmx"
    return await _file(lambda out: lib.memory().export_tmx(out, src or None, tgt or None), name, "application/x-tmx+xml")


@router.post("/memory/tmx")
async def tmx_in(request: Request, src: str = "", tgt: str = "") -> dict:
    data, _ = await _sent(request)
    return await _run(lambda: lib.memory().import_tmx(data, src or None, tgt or None))


@router.get("/terms")
async def term_list(request: Request, src: str = "", tgt: str = "", search: str = "", count: int = 5000) -> dict:
    start = request.query_params.get("from") or "0"
    return await _run(termbase.rows, src, tgt, search, int(start) if start.isdigit() else 0, max(1, min(20000, count)))


@router.post("/terms")
async def term_save(body: dict) -> dict:
    return await _run(termbase.save, body)


@router.delete("/terms/{ident}")
async def term_drop(ident: str) -> dict:
    await _run(termbase.remove, ident)
    return {"ok": True}


@router.post("/terms/import")
async def term_import(request: Request, src: str = "", tgt: str = "") -> dict:
    data, name = await _sent(request)
    return await _run(termbase.load, data if data.seekable() else io.BytesIO(data.read()), name, src, tgt)


@router.get("/terms/export")
async def term_export(src: str = "", tgt: str = "") -> FileResponse:
    return await _file(lambda out: lib.terms().export_tbx(out, [t for t in (src, tgt) if t] or None), "terms.tbx", "application/x-tbx+xml")
