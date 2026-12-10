import base64
import json
import re
import threading
import time
import urllib.parse
from pathlib import Path

from app.core import config
from app.services import connect
from app.services.connect import ConnectError

NAME = "docusign"
HOSTS = {"demo": "https://account-d.docusign.com", "production": "https://account.docusign.com"}
SCOPE = "signature extended"
EMAIL = re.compile(r"^[^@\s<>\"]+@[^@\s<>\"]+\.[^@\s<>\"]+$")
STATUSES = ("created", "sent", "delivered", "signed", "completed", "declined", "voided")
_index_lock = threading.Lock()


def host(s: dict) -> str:
    return HOSTS.get(str(s.get("environment") or "production").lower(), HOSTS["production"])


def _authorize(s: dict, state: str, challenge: str, redirect: str) -> str:
    query = urllib.parse.urlencode({"response_type": "code", "scope": SCOPE, "client_id": s["clientId"], "redirect_uri": redirect, "state": state,
                                    "code_challenge": challenge, "code_challenge_method": "S256"})
    return f"{host(s)}/oauth/auth?{query}"


def _token(s: dict, form: dict) -> dict:
    head = {}
    if s.get("clientSecret"):
        head["Authorization"] = connect.basic(s["clientId"], s["clientSecret"])
    else:
        form = {**form, "client_id": s["clientId"]}
    code, raw, _ = connect.http("POST", f"{host(s)}/oauth/token", headers=head, form=form)
    answer = connect.as_json(raw)
    if code != 200 or not answer.get("access_token"):
        raise ConnectError(f"DocuSign did not accept the sign-in ({code}): {connect.said(raw)}", 401)
    return {"access_token": answer["access_token"], "expires_at": connect.expires_at(answer), **({"refresh_token": answer["refresh_token"]} if answer.get("refresh_token") else {})}


def _exchange(s: dict, code: str, verifier: str, redirect: str, _extra: dict) -> dict:
    tokens = _token(s, {"grant_type": "authorization_code", "code": code, "code_verifier": verifier, "redirect_uri": redirect})
    status, raw, _ = connect.http("GET", f"{host(s)}/oauth/userinfo", headers={"Authorization": f"Bearer {tokens['access_token']}"})
    info = connect.as_json(raw) if status == 200 else {}
    accounts = [a for a in info.get("accounts") or [] if isinstance(a, dict) and a.get("account_id") and a.get("base_uri")]
    if not accounts:
        raise ConnectError("DocuSign signed you in, but your sign-in has no eSignature account formpdf can send from.", 403)
    account = next((a for a in accounts if a.get("is_default")), accounts[0])
    tokens.update({"account": str(account["account_id"]), "base": str(account["base_uri"]).rstrip("/"),
                   "user": {"name": str(info.get("name") or ""), "email": str(info.get("email") or ""), "account": str(account.get("account_name") or "")}})
    return tokens


def _refresh(s: dict, data: dict) -> dict:
    return _token(s, {"grant_type": "refresh_token", "refresh_token": data["refresh_token"]})


connect.register(connect.Provider(NAME, "DocuSign", _authorize, _exchange, _refresh, needs_secret=False))


def _call(method: str, path: str, **kw) -> tuple[int, bytes]:
    data = connect.tokens(NAME)
    url = f"{data['base']}/restapi/v2.1/accounts/{urllib.parse.quote(data['account'], safe='')}{path}"
    head = {"Authorization": f"Bearer {data['access_token']}", **kw.pop("headers", {})}
    code, raw, _ = connect.http(method, url, headers=head, **kw)
    if code == 401:
        connect.store(NAME, {**data, "expires_at": 0})
        data = connect.tokens(NAME)
        head["Authorization"] = f"Bearer {data['access_token']}"
        code, raw, _ = connect.http(method, url, headers=head, **kw)
    if code == 401:
        connect.store(NAME, None)
        raise ConnectError("Your DocuSign sign-in has ended. Sign in again.", 401)
    if code >= 400:
        raise ConnectError(f"DocuSign answered {code}: {connect.said(raw)}", 502 if code >= 500 else 400)
    return code, raw


def placeable(fields: list[dict]) -> list[dict]:
    """Signature fields, and empty text fields for initials or a date, as places DocuSign can put a signature, initials or the signing date."""
    out = []
    for f in fields:
        name, text = str(f.get("name") or ""), f.get("type") == "text" and not f.get("value")
        kind = ("sign" if f.get("type") == "signature" else "initial" if text and re.search(r"initial", name, re.I)
                else "date" if text and (f.get("format") or re.search(r"date", name, re.I)) else "")
        if kind and f.get("value") != "signed":
            out.append({"name": f.get("name") or "", "kind": kind, "page": int(f.get("page") or 1), "x": float(f.get("x") or 0), "y": float(f.get("y") or 0),
                        "w": float(f.get("w") or 0), "h": float(f.get("h") or 0)})
    return out


def _signers(people: list[dict]) -> list[dict]:
    out = []
    for i, p in enumerate(people):
        name, email = str(p.get("name") or "").strip()[:100], str(p.get("email") or "").strip()[:100]
        if not name or not EMAIL.match(email):
            raise ConnectError(f"Signer {i + 1} needs a name and an email address.", 400)
        out.append({"name": name, "email": email, "recipientId": str(i + 1), "routingOrder": str(int(p.get("order") or i + 1))})
    if not out:
        raise ConnectError("Add at least one signer.", 400)
    return out


def envelope(data: bytes, name: str, subject: str, message: str, people: list[dict], places: list[dict], draft: bool) -> dict:
    signers = _signers(people)
    for place in places:
        who = int(place.get("signer") or 1)
        if not 1 <= who <= len(signers):
            raise ConnectError(f"The field {place.get('name')} is given to a signer who is not on the list.", 400)
        tab = {"documentId": "1", "pageNumber": str(int(place["page"])), "xPosition": str(max(0, round(float(place["x"])))),
               "yPosition": str(max(0, round(float(place["y"])))), "tabLabel": str(place.get("name") or "")[:100]}
        tabs = signers[who - 1].setdefault("tabs", {})
        tabs.setdefault({"date": "dateSignedTabs", "initial": "initialHereTabs"}.get(str(place.get("kind")), "signHereTabs"), []).append(tab)
    if not draft and any("tabs" not in s for s in signers):
        raise ConnectError("Every signer needs at least one place to sign. Give each one a field, or place the fields in DocuSign.", 400)
    title = Path(name).stem or "Document"
    body = {"emailSubject": (subject.strip() or f"Please sign: {title}")[:100], "emailBlurb": message.strip()[:10000],
            "documents": [{"documentId": "1", "name": title[:100], "fileExtension": "pdf", "documentBase64": base64.b64encode(data).decode("ascii")}],
            "recipients": {"signers": signers}, "status": "created" if draft else "sent"}
    _code, raw = _call("POST", "/envelopes", json_body=body, timeout=600)
    answer = connect.as_json(raw)
    envelope_id = str(answer.get("envelopeId") or "")
    if not envelope_id:
        raise ConnectError("DocuSign did not say which envelope it made.", 502)
    track(envelope_id, title, answer.get("status") or body["status"])
    return {"envelopeId": envelope_id, "status": answer.get("status") or body["status"]}


def sender_view(envelope_id: str) -> str:
    connect.serve_for(NAME, 1800)
    _code, raw = _call("POST", f"/envelopes/{urllib.parse.quote(envelope_id, safe='')}/views/sender", json_body={"returnUrl": connect.done_uri(NAME)})
    url = str(connect.as_json(raw).get("url") or "")
    if not url:
        raise ConnectError("DocuSign did not give a page to place the fields on.", 502)
    return url


def _index_file() -> Path:
    return config.data_dir() / "DocuSign" / "envelopes.json"


def _index() -> list[dict]:
    try:
        data = json.loads(_index_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [e for e in data if isinstance(e, dict) and e.get("id")] if isinstance(data, list) else []


def _write_index(items: list[dict]) -> None:
    _index_file().parent.mkdir(parents=True, exist_ok=True)
    part = _index_file().with_suffix(".part")
    part.write_text(json.dumps(items[:200], indent=1), encoding="utf-8")
    part.replace(_index_file())


def track(envelope_id: str, name: str, status: str) -> None:
    with _index_lock:
        items = [e for e in _index() if e["id"] != envelope_id]
        items.insert(0, {"id": envelope_id, "name": name, "status": status, "sent": time.time(), "checked": time.time()})
        _write_index(items)


def envelopes(fresh: bool = True, limit: int = 30) -> list[dict]:
    items = _index()[:limit]
    if fresh:
        for e in items:
            if e.get("status") in ("completed", "declined", "voided"):
                continue
            try:
                _code, raw = _call("GET", f"/envelopes/{urllib.parse.quote(e['id'], safe='')}")
            except ConnectError as err:
                if err.status == 401:
                    raise
                continue
            answer = connect.as_json(raw)
            e["status"] = str(answer.get("status") or e.get("status") or "")
            e["checked"] = time.time()
        with _index_lock:
            known = {e["id"]: e for e in items}
            _write_index([known.get(e["id"], e) for e in _index()])
    return items


def signed_copy(envelope_id: str) -> Path:
    entry = next((e for e in _index() if e["id"] == envelope_id), {"name": "Document"})
    _code, raw = _call("GET", f"/envelopes/{urllib.parse.quote(envelope_id, safe='')}/documents/combined", headers={"Accept": "application/pdf"}, timeout=600)
    if b"%PDF-" not in raw[:1024]:
        raise ConnectError("DocuSign did not send back a PDF.", 502)
    where = config.data_dir() / "DocuSign" / re.sub(r"[^0-9A-Za-z-]", "_", envelope_id)
    where.mkdir(parents=True, exist_ok=True)
    base = re.sub(r"[\x00-\x1f<>:\"/\\|?*]", "_", entry.get("name") or "Document").strip(" .") or "Document"
    path = where / f"{base} (signed).pdf"
    part = path.with_name(f".{path.name}.part")
    part.write_bytes(raw)
    part.replace(path)
    return path
