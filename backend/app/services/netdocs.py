import json
import os
import re
import shutil
import sys
import threading
import time
import urllib.parse
from pathlib import Path

from app.core import config
from app.services import connect
from app.services.connect import ConnectError

NAME = "netdocuments"
REGIONS = {
    "us": ("United States", "https://vault.netvoyage.com", "https://api.vault.netvoyage.com"),
    "eu": ("Europe", "https://eu.netdocuments.com", "https://api.eu.netdocuments.com"),
    "de": ("Germany", "https://de.netdocuments.com", "https://api.de.netdocuments.com"),
    "au": ("Australia", "https://au.netdocuments.com", "https://api.au.netdocuments.com"),
    "ca": ("Canada", "https://can.netdocuments.com", "https://api.can.netdocuments.com"),
}
SCOPE = "read edit"
DOC_NUMBER = re.compile(r"(?<!\d)(\d{4}-\d{4}-\d{4})(?!\d)")
_links_lock = threading.Lock()


def region(code: str | None) -> tuple[str, str, str]:
    return REGIONS.get((code or "us").lower(), REGIONS["us"])


def _authorize(s: dict, state: str, _challenge: str, redirect: str) -> str:
    login = region(s.get("region"))[1]
    query = urllib.parse.urlencode({"client_id": s["clientId"], "scope": SCOPE, "response_type": "code", "redirect_uri": redirect, "state": state})
    return f"{login}/neWeb2/OAuth.aspx?{query}"


def _token(s: dict, form: dict, api: str) -> dict:
    code, raw, _ = connect.http("POST", f"{api}/v1/OAuth", headers={"Authorization": connect.basic(s["clientId"], s["clientSecret"])}, form=form)
    answer = connect.as_json(raw)
    if code != 200 or not answer.get("access_token"):
        raise ConnectError(f"NetDocuments did not accept the sign-in ({code}): {connect.said(raw)}", 401)
    return {"access_token": answer["access_token"], "expires_at": connect.expires_at(answer), **({"refresh_token": answer["refresh_token"]} if answer.get("refresh_token") else {})}


def _exchange(s: dict, code: str, _verifier: str, redirect: str, extra: dict) -> dict:
    code_region = (extra.get("region") or "us").lower()
    api = region(code_region)[2]
    tokens = _token(s, {"grant_type": "authorization_code", "code": code, "redirect_uri": redirect}, api)
    tokens["region"] = code_region if code_region in REGIONS else "us"
    status, raw, _ = connect.http("GET", f"{api}/v1/User/info", headers={"Authorization": f"Bearer {tokens['access_token']}"})
    info = connect.as_json(raw) if status == 200 else {}
    tokens["user"] = {"name": str(info.get("displayName") or info.get("name") or info.get("id") or ""), "email": str(info.get("email") or ""),
                      "region": REGIONS[tokens["region"]][0]}
    return tokens


def _refresh(s: dict, data: dict) -> dict:
    return _token(s, {"grant_type": "refresh_token", "refresh_token": data["refresh_token"]}, region(data.get("region"))[2])


connect.register(connect.Provider(NAME, "NetDocuments", _authorize, _exchange, _refresh, needs_secret=True))


def _call(method: str, path: str, *, params: dict | None = None, **kw) -> tuple[int, bytes, dict]:
    data = connect.tokens(NAME)
    api = region(data.get("region"))[2]
    url = f"{api}{path}" + (f"?{urllib.parse.urlencode(params)}" if params else "")
    head = {"Authorization": f"Bearer {data['access_token']}", **kw.pop("headers", {})}
    code, raw, headers = connect.http(method, url, headers=head, **kw)
    if code == 401:
        connect.store(NAME, {**data, "expires_at": 0})
        data = connect.tokens(NAME)
        head["Authorization"] = f"Bearer {data['access_token']}"
        code, raw, headers = connect.http(method, url, headers=head, **kw)
    if code == 401:
        connect.store(NAME, None)
        raise ConnectError("Your NetDocuments sign-in has ended. Sign in again.", 401)
    if code == 403:
        raise ConnectError(f"NetDocuments says you may not do that here: {connect.said(raw)}", 403)
    if code == 404:
        raise ConnectError("NetDocuments has no such document or place, or you cannot see it.", 404)
    if code >= 400:
        raise ConnectError(f"NetDocuments answered {code}: {connect.said(raw)}", 502)
    return code, raw, headers


def _attrs(item: dict) -> dict:
    a = item.get("standardAttributes") if isinstance(item.get("standardAttributes"), dict) else item
    return {"id": str(a.get("id") or item.get("envId") or item.get("id") or ""), "envId": str(item.get("envId") or a.get("envId") or ""),
            "name": str(a.get("name") or ""), "extension": str(a.get("extension") or "").lower(), "modified": str(a.get("modified") or a.get("modifiedDate") or ""),
            "size": a.get("size") or 0, "version": a.get("officialVer") or a.get("latestVersionNumber") or a.get("version") or 0,
            "checkedOut": bool(a.get("checkedOut") or (a.get("checkedOutTo") or "")), "modifiedBy": str(a.get("modifiedBy") or "")}


def cabinets() -> list[dict]:
    _code, raw, _ = _call("GET", "/v1/User/cabinets")
    data = json.loads(raw.decode("utf-8") or "[]")
    items = data if isinstance(data, list) else data.get("list") or []
    return [{"id": str(c.get("id") or ""), "name": str(c.get("name") or c.get("id") or "")} for c in items if isinstance(c, dict) and c.get("id")]


def search(cabinet: str, text: str = "", top: int = 50) -> list[dict]:
    if not cabinet:
        raise ConnectError("Choose a cabinet first.", 400)
    words = " ".join(re.sub(r"[(){}=^]", " ", text or "").split())
    query = f"{words} =11(pdf)" if words else "=11(pdf)"
    _code, raw, _ = _call("GET", f"/v1/Search/{urllib.parse.quote(cabinet, safe='')}", params={"q": query, "$select": "standardAttributes", "$orderby": "lastMod desc", "$top": str(max(1, min(int(top), 200)))})
    data = connect.as_json(raw)
    rows = [_attrs(x) for x in data.get("list") or data.get("results") or [] if isinstance(x, dict)]
    return [r for r in rows if r["id"] and r["extension"] in ("pdf", "")]


def folder() -> Path:
    return config.data_dir() / "NetDocuments"


def _links_file() -> Path:
    return folder() / "links.json"


def _links() -> dict:
    try:
        data = json.loads(_links_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _link(path: str, entry: dict | None) -> None:
    with _links_lock:
        data = _links()
        key = os.path.normcase(os.path.abspath(path))
        if entry is None:
            data.pop(key, None)
        else:
            data[key] = entry
        folder().mkdir(parents=True, exist_ok=True)
        part = _links_file().with_suffix(".part")
        part.write_text(json.dumps(data, indent=1), encoding="utf-8")
        part.replace(_links_file())


def linked(path: str | None) -> dict | None:
    if not path:
        return None
    return _links().get(os.path.normcase(os.path.abspath(path)))


def _safe(name: str) -> str:
    base = re.sub(r"[\x00-\x1f<>:\"/\\|?*]", "_", name).strip(" .") or "document"
    return base if base.lower().endswith(".pdf") else f"{base}.pdf"


def download(doc: str) -> tuple[Path, dict]:
    doc = doc.strip()
    _c, raw, _ = _call("GET", f"/v1/Document/{urllib.parse.quote(doc, safe='')}/info")
    info = _attrs(connect.as_json(raw))
    _c, body, _ = _call("GET", f"/v1/Document/{urllib.parse.quote(doc, safe='')}", timeout=600)
    if b"%PDF-" not in body[:1024]:
        raise ConnectError(f"{info['name'] or doc} in NetDocuments is not a PDF.", 415)
    where = folder() / re.sub(r"[^0-9A-Za-z-]", "_", info["id"] or doc)
    where.mkdir(parents=True, exist_ok=True)
    path = where / _safe(info["name"] or doc)
    part = path.with_name(f".{path.name}.part")
    part.write_bytes(body)
    part.replace(path)
    entry = {"id": info["id"] or doc, "name": info["name"], "version": info["version"], "region": (connect.load(NAME) or {}).get("region", "us"), "at": time.time()}
    _link(str(path), entry)
    return path, entry


def new_version(doc: str, data: bytes, note: str = "") -> dict:
    params = {"extension": "pdf", "official": "true", "addToRecent": "true"}
    if note:
        params["version_description"] = note[:250]
    _c, raw, _ = _call("PUT", f"/v1/Document/{urllib.parse.quote(doc, safe='')}/new", params=params, body=data, headers={"Content-Type": "application/octet-stream"}, timeout=600)
    answer = connect.as_json(raw)
    return {"id": doc, "version": answer.get("version") or answer.get("versionNumber") or answer.get("verNo") or ""}


def upload(destination: str, name: str, data: bytes) -> dict:
    if not destination:
        raise ConnectError("Choose where in NetDocuments the PDF goes.", 400)
    body, kind = connect.multipart({"destination": destination, "partialProfiling": "true", "addToRecent": "true"}, {"file": (_safe(name), data, "application/pdf")})
    _c, raw, _ = _call("POST", "/v1/Document/upload", body=body, headers={"Content-Type": kind}, timeout=600)
    answer = connect.as_json(raw)
    a = answer.get("standardAttributes") if isinstance(answer.get("standardAttributes"), dict) else answer
    return {"id": str(a.get("id") or answer.get("envId") or ""), "name": str(a.get("name") or name)}


def check_in(doc: str, name: str, data: bytes) -> dict:
    body, kind = connect.multipart({"id": doc, "extension": "pdf", "addToRecent": "true"}, {"file": (_safe(name), data, "application/pdf")})
    _call("POST", "/v1/Document/checkin", body=body, headers={"Content-Type": kind}, timeout=600)
    return {"id": doc}


def echo_roots() -> list[Path]:
    roots: list[Path] = []
    if sys.platform.startswith("win"):
        try:
            import winreg
            for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
                try:
                    with winreg.OpenKey(hive, r"SOFTWARE\NetVoyage\NetDocuments") as key:
                        value, _kind = winreg.QueryValueEx(key, "EchoingFolderPath")
                        if value:
                            roots.append(Path(os.path.expandvars(str(value))))
                except OSError:
                    continue
        except ImportError:
            pass
    roots.append(Path.home() / "ND Office Echo")
    return list(dict.fromkeys(roots))


def echo(path: str | None) -> dict:
    """Whether a file was opened through ndOffice (it sits in ndOffice's Echo folder) and the document number its path names."""
    if not path:
        return {"echo": False}
    full = os.path.normcase(os.path.abspath(path))
    inside = any(full.startswith(os.path.normcase(os.path.abspath(r)) + os.sep) for r in echo_roots())
    if not inside:
        return {"echo": False}
    found = DOC_NUMBER.findall(path)
    return {"echo": True, "id": found[-1] if found else ""}


def link_new(path: str | None, doc: str, name: str) -> None:
    if path:
        _link(path, {"id": doc, "name": name, "version": 1, "region": (connect.load(NAME) or {}).get("region", "us"), "at": time.time()})


def place_copy(src: Path, doc: str, name: str) -> Path:
    where = folder() / re.sub(r"[^0-9A-Za-z-]", "_", doc)
    where.mkdir(parents=True, exist_ok=True)
    path = where / _safe(name)
    copy_local(src, str(path))
    return path


def copy_local(src: Path, path: str) -> None:
    target = Path(path)
    part = target.with_name(f".{target.name}.part")
    shutil.copyfile(src, part)
    part.replace(target)
