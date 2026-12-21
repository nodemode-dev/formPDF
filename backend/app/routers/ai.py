import asyncio
import time

from fastapi import APIRouter, HTTPException, Request

from app.core import window_key
from app.services import ai, alttext, providers
from app.services.pdf import docs

router = APIRouter()


def _pw(doc_id: str) -> list[str]:
    prot = docs.meta(doc_id).get("protect") or {}
    return [p for p in (prot.get("owner"), prot.get("password")) if p]


@router.get("/ai/settings")
def get_settings(request: Request, look: bool = False) -> dict:
    if look:
        window_key.require(request)
        providers.look()
    return ai.settings()


@router.post("/ai/settings")
async def set_settings(body: dict, request: Request) -> dict:
    window_key.require(request)
    try:
        return await asyncio.to_thread(ai.save_settings, body)
    except ValueError as e:
        raise HTTPException(400, str(e)) from None


@router.get("/ai/models")
async def list_models(id: str = "") -> dict:
    try:
        return {"models": await asyncio.to_thread(ai.models, id or None)}
    except ValueError as e:
        raise HTTPException(400, str(e)) from None


@router.post("/ai/test")
async def test() -> dict:
    started = time.time()
    try:
        text = await asyncio.to_thread(ai.chat, "Reply with the single word: ready", system="You are a connection test.", max_tokens=20)
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    return {"ok": True, "text": text[:200], "ms": int((time.time() - started) * 1000)}


@router.post("/ai/ask")
async def ask(body: dict) -> dict:
    doc_id = str(body.get("doc") or "")
    if not docs.valid(doc_id):
        raise HTTPException(404, "Open a PDF first")
    kind = "summary" if body.get("kind") == "summary" else "ask"
    question = str(body.get("question") or "").strip()
    if kind == "ask" and not question:
        raise HTTPException(400, "Ask a question")
    if ai.settings()["provider"] == "agent":
        length = str(body.get("length") or "medium")
        text = question if kind == "ask" else f"Summarise this PDF {ai.LENGTHS.get(length, ai.LENGTHS['medium'])}, citing pages."
        item = ai.post_question(doc_id, docs.meta(doc_id).get("name") or "document.pdf", text, kind)
        return {"waiting": True, "id": item["id"]}
    fn = ai.summary if kind == "summary" else ai.ask
    try:
        _text, data = await asyncio.to_thread(fn, docs.path_of(doc_id), None, args={"question": question, "length": body.get("length")},
                                              pages=body.get("pages") or None, passwords=_pw(doc_id))
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    return {"waiting": False, **data}


@router.post("/ai/alt")
async def alt(body: dict) -> dict:
    doc_id = str(body.get("doc") or "")
    if not docs.valid(doc_id):
        raise HTTPException(404, "Open a PDF first")
    ids = [str(i) for i in body.get("ids") or []][:200]
    try:
        _text, data = await asyncio.to_thread(alttext.drafts, docs.path_of(doc_id), args={"ids": ids}, passwords=_pw(doc_id))
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    if data.get("waiting"):
        item = ai.post_question(doc_id, docs.meta(doc_id).get("name") or "document.pdf", data["question"], "alt")
        return {"waiting": True, "id": item["id"], "figures": data["figures"]}
    return data


@router.get("/ai/questions/{qid}")
async def question(qid: str) -> dict:
    item = ai.PENDING.get(qid)
    if item is None:
        raise HTTPException(404, "That question is no longer waiting")
    out = dict(item)
    if item.get("answer") and item.get("kind") == "alt":
        try:
            out["drafts"] = alttext.parse_answer(item["answer"])
        except ValueError as e:
            out["error"] = str(e)
    elif item.get("answer"):
        texts = await asyncio.to_thread(lambda: ai.core.extract_text(docs.path_of(item["doc"]), None, _pw(item["doc"])))
        out["citations"] = ai.citations(item["answer"], texts)
    return out


@router.delete("/ai/questions/{qid}")
async def cancel(qid: str) -> dict:
    ai.PENDING.pop(qid, None)
    return {"ok": True}
