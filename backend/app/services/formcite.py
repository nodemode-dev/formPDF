import http.client
import json
import os
import re
import threading
import urllib.parse
from pathlib import Path

from app.services import connect, formportal_paths

KEY = "formcite"
HOST, NAME = "formpdf", "FormPDF"
API = "/api/cite/v1"
PORT = 8330
LOCATORS = ("page", "chapter", "section", "figure", "paragraph", "volume")
MISSING = "FormCite is not installed on this computer. Install it, open it once, then connect."
STOPPED = "FormCite is not running. Open FormCite, then try again."
UNPAIRED = "FormCite is not connected yet. Connect it in Preferences, Plugins, FormCite."
REVOKED = "FormCite no longer accepts formpdf's connection. Connect again in Preferences, Plugins, FormCite."
READ_ONLY = "FormCite lets formpdf read only. Connect again and allow adding to the library."
GONE = "An item cited here is not in the FormCite library that is open now. Open the library it came from in FormCite."
_pair: dict = {}
_lock = threading.Lock()


class CiteError(ValueError):
    def __init__(self, message: str, status: int = 400, code: str = "") -> None:
        super().__init__(message)
        self.status = status
        self.code = code


def data_dir() -> Path:
    raw = os.environ.get("FORMCITE_DATA_DIR", "").strip()
    return Path(raw).expanduser() if raw else Path.home() / "FormCite"


def port() -> int:
    try:
        return int(json.loads((data_dir() / "engine.json").read_text(encoding="utf-8")).get("port"))
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    try:
        return int(os.environ.get("FORMCITE_ENGINE_PORT") or PORT)
    except ValueError:
        return PORT


def installed() -> bool:
    return data_dir().is_dir() or formportal_paths.install_path("formcite") is not None


def kept() -> dict:
    return connect.load(KEY) or {}


def _http(method: str, path: str, body: dict | None, headers: dict, timeout: float) -> tuple[int, object]:
    conn = http.client.HTTPConnection("127.0.0.1", port(), timeout=timeout)
    try:
        data = None if body is None else json.dumps(body).encode("utf-8")
        conn.request(method, path, body=data, headers={"Accept": "application/json", **({"Content-Type": "application/json"} if data is not None else {}), **headers})
        res = conn.getresponse()
        raw = res.read()
    except (OSError, http.client.HTTPException):
        raise CiteError(STOPPED if installed() else MISSING, 503, "stopped" if installed() else "missing") from None
    finally:
        conn.close()
    try:
        return res.status, json.loads(raw.decode("utf-8") or "null")
    except (UnicodeDecodeError, ValueError):
        return res.status, None


def _said(data: object, code: int) -> str:
    detail = data.get("detail") if isinstance(data, dict) else None
    if isinstance(detail, str) and detail.strip():
        return detail.strip()[:300]
    if isinstance(detail, list):
        return "; ".join(str(d.get("msg") or "") for d in detail if isinstance(d, dict))[:300]
    return f"it answered {code}"


def call(method: str, path: str, body: dict | None = None, params: dict | None = None, timeout: float = 30) -> object:
    token = kept().get("token")
    if not token:
        raise CiteError(UNPAIRED, 409, "unpaired")
    query = "?" + urllib.parse.urlencode({k: v for k, v in params.items() if v is not None}) if params else ""
    code, data = _http(method, f"{API}{path}{query}", body, {"Authorization": f"Bearer {token}"}, timeout)
    if code < 400:
        return data
    said = _said(data, code)
    if code == 403:
        raise CiteError(READ_ONLY, 403, "readonly") if "only read" in said else CiteError(REVOKED, 409, "revoked")
    if code == 404 and path.startswith(("/items", "/cite", "/document", "/bibliography")):
        raise CiteError(GONE, 404, "gone")
    raise CiteError(f"FormCite: {said}", 502 if code >= 500 else 400, "refused")


def status() -> dict:
    have = kept()
    out = {"state": "unpaired", "scope": have.get("scope") if have.get("token") else None, "waiting": bool(_pair.get("id"))}
    try:
        code, data = _http("GET", f"{API}/status", None, {"Authorization": f"Bearer {have['token']}"} if have.get("token") else {}, 3)
    except CiteError as e:
        return {**out, "state": e.code, "say": str(e)}
    if not have.get("token"):
        return {**out, "say": UNPAIRED}
    if code == 403:
        return {**out, "state": "revoked", "say": REVOKED}
    if code != 200 or not isinstance(data, dict):
        return {**out, "state": "stopped", "say": STOPPED}
    lib = data.get("library") if isinstance(data.get("library"), dict) else {}
    engine = data.get("style_engine") if isinstance(data.get("style_engine"), dict) else {}
    return {**out, "state": "ready", "say": "", "version": data.get("version"), "library": lib.get("name"), "items": (lib.get("counts") or {}).get("active"),
            "scope": (data.get("caller") or {}).get("scope") or have.get("scope"), "styles": engine.get("available") is not False}


def pair(write: bool = True) -> dict:
    code, data = _http("POST", f"{API}/pair", {"host": HOST, "name": NAME, "scope": "write" if write else "read"}, {}, 5)
    if code >= 400 or not isinstance(data, dict) or not data.get("request_id"):
        raise CiteError(f"FormCite: {_said(data, code)}", 502, "refused")
    with _lock:
        _pair.clear()
        _pair.update({"id": str(data["request_id"]), "secret": str(data.get("secret") or "")})
    return {"status": "pending", "expires": data.get("expires_at")}


def poll() -> dict:
    with _lock:
        rid, secret = _pair.get("id"), _pair.get("secret")
    if not rid:
        return {"status": "none"}
    code, data = _http("GET", f"{API}/pair/{urllib.parse.quote(rid, safe='')}", None, {"X-FormCite-Pair-Secret": secret or ""}, 5)
    data = data if isinstance(data, dict) else {}
    state = "expired" if code == 404 else str(data.get("status") or "unknown")
    if state == "approved" and data.get("token"):
        connect.store(KEY, {"token": data["token"], "scope": data.get("scope") or "read"})
    if state != "pending":
        with _lock:
            if _pair.get("id") == rid:
                _pair.clear()
    return {"status": state, "scope": data.get("scope")}


def stop_waiting() -> None:
    with _lock:
        _pair.clear()


def forget() -> None:
    stop_waiting()
    connect.store(KEY, None)


def search(query: str, limit: int = 25) -> list[dict]:
    q = query.strip()
    got = call("GET", "/search", params={"q": q, "limit": limit}) if q else call("GET", "/items", params={"limit": limit, "sort": "updated"})
    return list(got.get("items") or []) if isinstance(got, dict) else []


def styles() -> dict:
    got, loc = call("GET", "/styles"), call("GET", "/locales")
    return {"common": got.get("common") or [], "styles": got.get("styles") or [], "locales": loc.get("locales") or [], "locale": loc.get("default") or "en-US"}


def document(citations: list[dict], style: str, locale: str) -> dict:
    return call("POST", "/document", {"citations": citations, "style": style, "locale": locale}, timeout=60)


def bibliography(ids: list[str], style: str, locale: str) -> dict:
    return call("POST", "/bibliography", {"ids": ids, "style": style, "locale": locale}, timeout=60)


DOI = re.compile(r"\b10\.\d{4,9}/[^\s\"<>{}|\\^`]+", re.I)
ARXIV = re.compile(r"\barXiv:\s?(\d{4}\.\d{4,5})", re.I)
SCAN_ITEMS = 10_000
SCAN_FILES = 500


def identifier(text: str) -> tuple[str, str]:
    m = DOI.search(text)
    if m:
        doi = m.group(0).rstrip(".,;:'’”*")
        while doi.endswith(")") and doi.count(")") > doi.count("("):
            doi = doi[:-1].rstrip(".,;:")
        return "doi", doi.lower()
    m = ARXIV.search(text)
    return ("arxiv", m.group(1)) if m else ("", "")


def _plain(title: object) -> str:
    return re.sub(r"[\W_]+", " ", str(title or "")).strip().casefold()


def find(about: dict) -> dict | None:
    title, doi, hashes = _plain(about.get("title")), about.get("doi") or "", set(about.get("sha256") or [])
    by_title, files, seen = None, [], 0
    while seen < SCAN_ITEMS:
        page = call("GET", "/items", params={"limit": 100, "offset": seen})
        rows = page.get("items") or []
        for row in rows:
            if doi and str(row.get("doi") or "").lower().removeprefix("https://doi.org/") == doi:
                return {"item": row, "by": "doi"}
            if by_title is None and len(title) > 5 and _plain(row.get("title")) == title:
                by_title = row
            if row.get("attachment_count"):
                files.append(row)
        seen += len(rows)
        if not rows or seen >= int(page.get("total") or 0):
            break
    for row in files[:SCAN_FILES] if hashes else []:
        if any(a.get("sha256") in hashes for a in call("GET", f"/items/{urllib.parse.quote(row['id'], safe='')}/attachments") or []):
            return {"item": row, "by": "file"}
    return {"item": by_title, "by": "title"} if by_title else None


def _names(text: str) -> list[dict]:
    out = []
    for name in re.split(r"\s*;\s*|\s+and\s+|\s*&\s*", text.strip()):
        family, comma, given = name.partition(",")
        if not comma:
            given, _, family = name.rpartition(" ")
        if family.strip():
            out.append({"family": family.strip()[:120], **({"given": given.strip()[:120]} if given.strip() else {})})
    return out[:50]


def add(about: dict) -> dict:
    known = find(about)
    if known:
        return {"added": False, **known}
    if kept().get("scope") != "write":
        raise CiteError(READ_ONLY, 403, "readonly")
    ident = about.get("doi") or (f"arXiv:{about['arxiv']}" if about.get("arxiv") else "")
    if ident:
        try:
            got = call("POST", "/items/from-identifier", {"text": ident}, timeout=60)
            return {"added": bool(got.get("added")), "item": got.get("item"), "by": "identifier"}
        except CiteError as e:
            if e.code != "refused":
                raise
    csl = {"type": "document", "title": str(about.get("title") or "Untitled")[:500]}
    if about.get("author"):
        csl["author"] = _names(str(about["author"]))
    if about.get("doi"):
        csl["DOI"] = about["doi"]
    return {"added": True, "item": call("POST", "/items", {"csl": csl}), "by": "properties"}
