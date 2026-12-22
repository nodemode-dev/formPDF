"""Sign-in to outside services through the person's own browser, and the calls made with that sign-in (backend HASHOUT 143)."""
import base64
import hashlib
import json
import os
import secrets
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import webbrowser
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable

from app.core import config
from app.services import connect_ids, providers

KEYCHAIN = "formpdf-connect"
WAIT_SECONDS = 600
DONE_PAGE = ("<!doctype html><meta charset=utf-8><title>formpdf</title><body style=\"font:16px system-ui;margin:3em;max-width:34em\">"
             "<h1 style=\"font-size:20px\">{title}</h1><p>{text}</p></body>")


class ConnectError(Exception):
    def __init__(self, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.status = status


@dataclass
class Provider:
    name: str
    title: str
    authorize: Callable[[dict, str, str, str], str]
    exchange: Callable[[dict, str, str, str, dict], dict]
    refresh: Callable[[dict, dict], dict]
    needs_secret: bool = False
    extra: dict = field(default_factory=dict)


PROVIDERS: dict[str, Provider] = {}
PENDING: dict[str, dict] = {}
_lock = threading.RLock()
_server: dict = {"http": None, "port": 0, "until": 0.0}
DONE = {"send": ("Sent for signature", "You can close this tab and go back to formpdf."),
        "save": ("Kept as a draft", "Nothing was sent yet. You can close this tab and go back to formpdf."),
        "cancel": ("Nothing was sent", "You can close this tab and go back to formpdf.")}


def register(provider: Provider) -> None:
    PROVIDERS[provider.name] = provider


def provider(name: str) -> Provider:
    if name not in PROVIDERS:
        raise ConnectError(f"formpdf does not connect to {name}", 404)
    return PROVIDERS[name]


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def settings(name: str) -> dict:
    merged: dict = {}
    for data in (connect_ids.CLIENTS, _read_json(config.data_dir() / "connect.json")):
        own = data.get(name)
        if isinstance(own, dict):
            merged.update({k: v for k, v in own.items() if v not in (None, "")})
    prefix = f"FORMPDF_{name.upper()}_"
    for key, env in (("clientId", "CLIENT_ID"), ("clientSecret", "CLIENT_SECRET"), ("environment", "ENVIRONMENT")):
        if os.environ.get(prefix + env, "").strip():
            merged[key] = os.environ[prefix + env].strip()
    return merged


def port() -> int:
    raw = os.environ.get("FORMPDF_CONNECT_PORT") or _read_json(config.data_dir() / "connect.json").get("redirectPort")
    try:
        return int(raw) if raw else connect_ids.REDIRECT_PORT
    except (TypeError, ValueError):
        return connect_ids.REDIRECT_PORT


def redirect_uri(name: str) -> str:
    return f"http://localhost:{port()}/{name}/callback"


def missing(name: str) -> str:
    p, s = provider(name), settings(name)
    if not s.get("clientId") or (p.needs_secret and not s.get("clientSecret")):
        return (f"{p.title} is not set up in this copy of formpdf yet: it needs the app registration formpdf's makers get from "
                f"{p.title}. Until then nobody can sign in from here.")
    return ""


def _keychain():
    try:
        import keyring
        return keyring
    except Exception:
        return None


def _file(name: str) -> Path:
    return config.data_dir() / "Connect" / f"{name}.json"


def load(name: str) -> dict | None:
    ring = _keychain()
    raw = None
    if ring is not None:
        try:
            raw = ring.get_password(KEYCHAIN, name)
        except Exception:
            raw = None
    plain = False
    if raw is None and _file(name).is_file():
        try:
            raw = _file(name).read_text(encoding="utf-8")
        except OSError:
            raw = None
        plain = bool(raw) and raw.lstrip().startswith("{")
        if raw and not plain:
            raw = providers.unseal(raw)
    try:
        data = json.loads(raw) if raw else None
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    if plain:
        store(name, data)
    return data


def store(name: str, data: dict | None) -> None:
    ring = _keychain()
    text = json.dumps(data) if data is not None else None
    kept = False
    if ring is not None:
        try:
            if text is None:
                try:
                    ring.delete_password(KEYCHAIN, name)
                except Exception:
                    pass
            else:
                ring.set_password(KEYCHAIN, name, text)
                kept = ring.get_password(KEYCHAIN, name) == text
        except Exception:
            kept = False
    path = _file(name)
    if text is None or kept:
        try:
            path.unlink()
        except OSError:
            pass
        return
    if ring is not None:
        try:
            ring.delete_password(KEYCHAIN, name)
        except Exception:
            pass
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    with os.fdopen(os.open(part, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        f.write(providers.seal(text))
    os.replace(part, path)


def _context() -> ssl.SSLContext:
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


def http(method: str, url: str, *, headers: dict | None = None, body: bytes | None = None, form: dict | None = None,
         json_body=None, timeout: float = 90.0) -> tuple[int, bytes, dict]:
    head = {"Accept": "application/json", "User-Agent": f"formpdf/{config.VERSION}", **(headers or {})}
    if form is not None:
        body = urllib.parse.urlencode(form).encode("utf-8")
        head.setdefault("Content-Type", "application/x-www-form-urlencoded")
    elif json_body is not None:
        body = json.dumps(json_body).encode("utf-8")
        head.setdefault("Content-Type", "application/json")
    request = urllib.request.Request(url, data=body, method=method, headers=head)
    try:
        with urllib.request.urlopen(request, timeout=timeout, context=_context()) as r:
            return r.status, r.read(), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read() or b"", dict(e.headers or {})
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        reason = getattr(e, "reason", e)
        raise ConnectError(f"formpdf could not reach {urllib.parse.urlsplit(url).hostname}: {reason}. Check the internet connection, then try again.", 502) from None


def as_json(raw: bytes) -> dict:
    try:
        data = json.loads(raw.decode("utf-8") or "{}")
    except (UnicodeDecodeError, ValueError):
        return {}
    return data if isinstance(data, dict) else {"list": data} if isinstance(data, list) else {}


def said(raw: bytes) -> str:
    data = as_json(raw)
    for key in ("error_description", "message", "Message", "error", "errorCode"):
        if isinstance(data.get(key), str) and data[key].strip():
            return data[key].strip()[:300]
    return raw.decode("utf-8", "replace").strip()[:300]


def multipart(fields: dict, files: dict) -> tuple[bytes, str]:
    """A multipart/form-data body: fields are text, files are (file name, bytes, content type)."""
    mark = "formpdf-" + uuid.uuid4().hex
    out = bytearray()
    for name, value in fields.items():
        out += f"--{mark}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n{value}\r\n".encode("utf-8")
    for name, (filename, data, kind) in files.items():
        safe = filename.replace('"', "'").replace("\r", " ").replace("\n", " ")
        out += f"--{mark}\r\nContent-Disposition: form-data; name=\"{name}\"; filename=\"{safe}\"\r\nContent-Type: {kind}\r\n\r\n".encode("utf-8")
        out += data + b"\r\n"
    out += f"--{mark}--\r\n".encode("utf-8")
    return bytes(out), f"multipart/form-data; boundary={mark}"


def _verifier() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(64)[:96]
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).decode("ascii").rstrip("=")
    return verifier, challenge


class _Callback(BaseHTTPRequestHandler):
    def log_message(self, *_args) -> None:
        return

    def do_GET(self) -> None:
        parts = urllib.parse.urlsplit(self.path)
        query = dict(urllib.parse.parse_qsl(parts.query))
        name = parts.path.strip("/").split("/")[0]
        if name in PROVIDERS and parts.path.rstrip("/").endswith("/done"):
            title, text = DONE.get(str(query.get("event") or "").lower(), (f"Done in {PROVIDERS[name].title}", DONE["send"][1]))
            self._page(200, title, text)
            return
        with _lock:
            wait = PENDING.get(query.get("state", ""))
        if not wait or wait["service"] != name or not parts.path.rstrip("/").endswith("/callback"):
            self._page(404, "formpdf did not expect this page", "Start the sign-in again from formpdf.")
            return
        title = PROVIDERS[name].title
        if query.get("error") or not query.get("code"):
            _finish(wait, error=f"{title} did not sign you in: {query.get('error_description') or query.get('error') or 'no code came back'}.")
            self._page(200, f"{title} did not sign you in", "Go back to formpdf to try again.")
            return
        threading.Thread(target=_exchange, args=(wait, query["code"]), daemon=True).start()
        self._page(200, f"Signed in to {title}", "You can close this tab and go back to formpdf.")

    def _page(self, status: int, title: str, text: str) -> None:
        body = DONE_PAGE.format(title=title, text=text).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


def _listen() -> None:
    with _lock:
        if _server["http"] is not None and _server["port"] == port():
            return
        _stop()
        try:
            server = ThreadingHTTPServer(("127.0.0.1", port()), _Callback)
        except OSError as e:
            raise ConnectError(f"formpdf could not listen on port {port()} for the sign-in to come back ({e.strerror or e}). "
                               "Close the program using that port, or set redirectPort in connect.json and register the matching address.", 409) from None
        server.daemon_threads = True
        _server["http"], _server["port"] = server, port()
        threading.Thread(target=server.serve_forever, name="connect-callback", daemon=True).start()


def _stop() -> None:
    server = _server["http"]
    _server["http"], _server["port"] = None, 0
    if server is not None:
        threading.Thread(target=server.shutdown, daemon=True).start()


def _settle() -> None:
    with _lock:
        now = time.time()
        for state in [s for s, w in PENDING.items() if now - w["started"] > WAIT_SECONDS * 2]:
            PENDING.pop(state, None)
        if not any(w["state"] == "waiting" for w in PENDING.values()) and now >= _server["until"]:
            _stop()


def serve_for(name: str, seconds: float) -> None:
    provider(name)
    _listen()
    with _lock:
        _server["until"] = max(_server["until"], time.time() + seconds)
    later = threading.Timer(seconds + 1, _settle)
    later.daemon = True
    later.start()


def done_uri(name: str) -> str:
    return f"http://localhost:{port()}/{name}/done"


def _finish(wait: dict, error: str = "") -> None:
    with _lock:
        wait["state"] = "failed" if error else "done"
        wait["error"] = error
    _settle()


def _exchange(wait: dict, code: str) -> None:
    p = PROVIDERS[wait["service"]]
    try:
        tokens = p.exchange(settings(p.name), code, wait["verifier"], wait["redirect"], wait["extra"])
        tokens["obtained"] = time.time()
        store(p.name, tokens)
    except ConnectError as e:
        _finish(wait, error=str(e))
        return
    except Exception as e:
        _finish(wait, error=f"{p.title} sign-in did not finish: {e}")
        return
    _finish(wait)


def begin(name: str, extra: dict | None = None, open_browser: bool = True) -> dict:
    p = provider(name)
    why = missing(name)
    if why:
        raise ConnectError(why, 409)
    _listen()
    state = secrets.token_urlsafe(24)
    verifier, challenge = _verifier()
    redirect = redirect_uri(name)
    wait = {"service": name, "state": "waiting", "error": "", "verifier": verifier, "redirect": redirect, "extra": dict(extra or {}), "started": time.time()}
    url = p.authorize({**settings(name), **wait["extra"]}, state, challenge, redirect)
    with _lock:
        for old, w in list(PENDING.items()):
            if w["service"] == name and w["state"] == "waiting":
                PENDING.pop(old, None)
        PENDING[state] = wait
    opened = False
    if open_browser:
        try:
            opened = webbrowser.open(url)
        except Exception:
            opened = False
    return {"state": state, "url": url, "opened": opened}


def progress(state: str) -> dict:
    with _lock:
        wait = PENDING.get(state)
        if wait is None:
            return {"state": "unknown", "error": "That sign-in is no longer waiting. Start it again."}
        if wait["state"] == "waiting" and time.time() - wait["started"] > WAIT_SECONDS:
            wait["state"], wait["error"] = "failed", "The sign-in took more than ten minutes. Start it again."
        out = {"state": wait["state"], "error": wait["error"]}
    if out["state"] != "waiting":
        _settle()
    return out


def cancel(state: str) -> None:
    with _lock:
        PENDING.pop(state, None)
    _settle()


def sign_out(name: str) -> None:
    provider(name)
    store(name, None)


def tokens(name: str) -> dict:
    """The stored tokens with an access token good for at least a minute more, refreshed when needed."""
    p = provider(name)
    data = load(name)
    if not data or not data.get("access_token"):
        raise ConnectError(f"Sign in to {p.title} first.", 401)
    if float(data.get("expires_at") or 0) - 60 > time.time():
        return data
    if not data.get("refresh_token"):
        store(name, None)
        raise ConnectError(f"Your {p.title} sign-in has ended. Sign in again.", 401)
    try:
        fresh = p.refresh(settings(name), data)
    except ConnectError:
        store(name, None)
        raise ConnectError(f"Your {p.title} sign-in has ended. Sign in again.", 401) from None
    merged = {**data, **fresh, "obtained": time.time()}
    store(name, merged)
    return merged


def expires_at(answer: dict) -> float:
    try:
        return time.time() + float(answer.get("expires_in") or 3600)
    except (TypeError, ValueError):
        return time.time() + 3600


def basic(client_id: str, secret: str) -> str:
    return "Basic " + base64.b64encode(f"{client_id}:{secret}".encode("utf-8")).decode("ascii")


def status(name: str) -> dict:
    p = provider(name)
    data = load(name) or {}
    why = missing(name)
    return {"service": name, "title": p.title, "ready": not why, "why": why, "signedIn": bool(data.get("access_token")),
            "user": data.get("user") or {}, "redirect": redirect_uri(name)}
