import platform
import sys

from fastapi import APIRouter, HTTPException, Request

from app.core import config, window_key
from app.services import session
from app.services import agent_paths, ai, office
from app.services.pdf import fontkit, ocr, spell

router = APIRouter()
NOTICES_CAP = 16 * 1024 * 1024
NETWORK = [
    {"id": "engine", "name": "The engine and this window", "state": "local", "note": "They talk only on this computer, at 127.0.0.1. PDFs never leave it."},
    {"id": "updates", "name": "Update check (desktop app)", "state": "off", "note": "This build has no update key, so it never checks. When one is set, formpdf asks before checking."},
    {"id": "ocr", "name": "Text recognition (OCR)", "state": "local", "note": "Runs on this computer with models installed alongside formpdf. Nothing is uploaded or downloaded."},
    {"id": "timestamp", "name": "Timestamp server (signing)", "state": "off", "note": "Only when you set a server in Preferences and tick Add a timestamp while signing: formpdf sends that server a fingerprint of the signature, never the PDF."},
    {"id": "office", "name": "Office files (LibreOffice)", "state": "local", "note": "Only when you create a PDF from an Office file: formpdf runs your own LibreOffice on this computer with macros off and linked content not updated, so nothing is fetched."},
    {"id": "scanners", "name": "Scanners", "state": "local", "note": "Only when you use Scan: formpdf looks for scanners on your local network and talks to the one you pick. Nothing goes past your network."},
    {"id": "formcite", "name": "FormCite (citations)", "state": "local", "note": "Only after you connect it: formpdf asks the FormCite app on this computer, at 127.0.0.1, for sources and formatted citations."},
]


def _available(module: str) -> bool:
    try:
        __import__(module)
        return True
    except Exception:
        return False


@router.get("/health")
def health() -> dict:
    return {"ok": True, "app": config.APP_NAME, "version": config.VERSION}


@router.get("/version")
def version() -> dict:
    return {"app": config.APP_NAME, "version": config.VERSION, "python": sys.version.split()[0], "platform": "android" if config.is_android() else platform.system().lower()}


@router.get("/fonts/{name}")
def font_file(name: str):
    from fastapi import HTTPException
    from fastapi.responses import FileResponse

    allowed = {p.name: p for p in config.fonts_dir().glob("*.ttf")}
    if name not in allowed:
        raise HTTPException(404, "No such font")
    return FileResponse(allowed[name], media_type="font/ttf", headers={"Cache-Control": "public, max-age=31536000, immutable"})


@router.get("/notices")
def notices():
    from fastapi.responses import PlainTextResponse

    try:
        with open(config.notices_path(), encoding="utf-8") as handle:
            text = handle.read(NOTICES_CAP + 1)
    except OSError:
        raise HTTPException(404, "The third-party notices are not in this build") from None
    if len(text) > NOTICES_CAP:
        raise HTTPException(500, "The third-party notices file is larger than expected")
    return PlainTextResponse(text)


@router.get("/capabilities")
def capabilities() -> dict:
    return {
        "pptx": _available("pptx"),
        "pdf": _available("pypdf") and _available("pypdfium2"),
        "pdfTables": _available("pdfplumber"),
        "docx": _available("docx"),
        "xlsx": _available("openpyxl"),
        "pdfCompose": _available("reportlab"),
        "desktop": config.is_desktop(),
        "android": config.is_android(),
        "dataDir": str(config.data_dir()),
        "port": config.port(),
        "fonts": sum(len(f["styles"]) for f in fontkit.available()),
        "spellLanguages": spell.languages(),
        "ocr": ocr.status(),
        "office": office.status(),
        "network": NETWORK + [ai.network_entry()],
    }


@router.get("/session")
def get_session() -> dict:
    return session.read()


@router.post("/session/dismiss")
def dismiss_session() -> dict:
    session.clear()
    return {"ok": True}


@router.post("/window/key")
async def claim_window_key(request: Request) -> dict:
    if window_key.stdout_mode():
        raise HTTPException(404, "Not Found")
    try:
        body = await request.json()
    except ValueError:
        body = {}
    code = body.get("code") if isinstance(body, dict) else None
    if not window_key.STATE["claimed"] and not window_key.claim_printable():
        raise HTTPException(404, window_key.CLAIM_CLOSED)
    key = window_key.claim(code)
    if key is None:
        if window_key.STATE["claimed"] and window_key.code_matches(code):
            raise HTTPException(409, "Another window already holds this engine's window key; use that window, or restart formpdf")
        raise HTTPException(403, window_key.CLAIM_CLOSED)
    return {"key": key}


@router.post("/window/signing-key")
def window_signing_key(request: Request) -> dict:
    window_key.require(request)
    return {"key": window_key.signing_key()}


@router.post("/window/ticket")
def window_ticket(request: Request) -> dict:
    window_key.require(request)
    return {"ticket": window_key.ticket()}


@router.get("/settings")
def get_settings() -> dict:
    return {**config.read_settings(), "secondWindowClaim": window_key.STATE["secondClaim"]}


@router.post("/settings")
def set_settings(patch: dict, request: Request) -> dict:
    window_key.require(request)
    allowed = {k: v for k, v in patch.items() if k in {"agentsAllowed", "outsideAgents", "claudeBin", "codexBin", "cursorBin", "antigravityBin", "grokBin", "claudeFolder", "claudeFirstMessage", "author", "units", "spellLang", "timestampUrl", "formScripts", "language", "sealNote", "agentTourSeen", agent_paths.SETTING}}
    if agent_paths.SETTING in allowed:
        try:
            allowed[agent_paths.SETTING] = agent_paths.setting_folders(allowed[agent_paths.SETTING])
        except agent_paths.BadPath as exc:
            raise HTTPException(400, str(exc)) from None
    if "sealNote" in allowed:
        allowed["sealNote"] = ""
    if "agentTourSeen" in allowed:
        allowed["agentTourSeen"] = allowed["agentTourSeen"] is True
    if "outsideAgents" in allowed:
        if allowed["outsideAgents"] not in ("ask", "allowed", "blocked"):
            raise HTTPException(400, "Agent access is ask, allowed or blocked")
        allowed["agentsAllowed"] = allowed["outsideAgents"] == "allowed"
    for key in ("claudeBin", "codexBin", "cursorBin", "antigravityBin", "grokBin", "claudeFolder", "claudeFirstMessage"):
        if key in allowed:
            allowed[key] = str(allowed[key] or "").strip()[:2000]
    if "language" in allowed:
        allowed["language"] = str(allowed["language"] or "en")[:8]
    if "formScripts" in allowed:
        allowed["formScripts"] = bool(allowed["formScripts"])
    if "timestampUrl" in allowed:
        url = str(allowed["timestampUrl"] or "").strip()[:300]
        if url and not url.startswith(("https://", "http://")):
            raise HTTPException(400, "A timestamp server address starts with https://")
        allowed["timestampUrl"] = url
    if isinstance(patch.get("dictionary"), list):
        allowed["dictionary"] = sorted({str(w).strip()[:64] for w in patch["dictionary"] if str(w).strip()})[:5000]
    if "spellLang" in allowed:
        allowed["spellLang"] = str(allowed["spellLang"] or "")[:24]
    return config.write_settings(allowed)
