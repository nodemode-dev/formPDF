import base64
import hashlib
import hmac
import json
import logging
import os
import posixpath
import re
import secrets
import stat
import sys
import time
from collections.abc import Callable
from pathlib import Path
from urllib.parse import parse_qs, parse_qsl

from fastapi import HTTPException, Request

from app.core.local_guard import EXTENSION_FILES

HEADER = "x-formpdf-window-key"
STDOUT_ENV = "FORMPDF_WINDOW_KEY_STDOUT"
CLAIM_ENV = "FORMPDF_WINDOW_CLAIM_CODE"
CLAIM_PRINT_ENV = "FORMPDF_WINDOW_CLAIM_PRINT"
LINE = "formpdf-window-key: "
CLAIM_LINE = "formpdf window: open "
REFUSED = "Only the formpdf window can do this"
AGENT_REFUSED = ("formpdf's MCP server needs its agent key. Connect through formpdf's stdio bridge (./formpdf mcp), "
                 "or run ./formpdf agents install to set up Claude Code, Codex, Cursor and Antigravity.")
CLAIM_CLOSED = ("This engine hands its window key only to the window it opened. Open formpdf (the app, or the address "
                "./formpdf printed in its terminal).")
CODE_MAX = 200
TICKET_LIFE = 30.0
SIGNED_MAX = 1860
READS = ("GET", "HEAD")
OPEN = ("/api/window/key", "/api/health", "/api/version")
OPEN_READS = (re.compile(r"/api/fonts/[^/]+"),)
AGENT_PATHS = ("/mcp",)
AGENT_READS = ("/api/commands",)
AGENT_RUNS = (re.compile(r"/api/commands/(?!catalogue$)[^/]+"),)
TICKETED = ("/api/events",)
SIGNED_READS = (
    re.compile(r"/api/pdf/[^/]+/render/[0-9]+"),
    re.compile(r"/api/pdf/[^/]+/file"),
    re.compile(r"/api/pdf/[^/]+/webfont"),
    re.compile(r"/api/pdf/[^/]+/items/under"),
    re.compile(r"/api/media/[^/]+"),
    re.compile(r"/api/chat/image/[^/]+"),
    re.compile(r"/api/plugins/[^/]+/window\.js"),
)
CALLER = "formpdf_caller"
SIGNATURE_PARAMS = ("fpx", "fps")
SIGNING_KEY = secrets.token_bytes(32)
SESSION_FILE = "window-session.json"
SESSION_MAX = 4096


def _digest(value: str) -> bytes:
    return hashlib.sha256(value.encode("utf-8")).digest()


KEY = secrets.token_urlsafe(32)
_CLAIM_GIVEN = os.environ.pop(CLAIM_ENV, "").strip()
CLAIM_CODE = _CLAIM_GIVEN or secrets.token_urlsafe(18)
STATE = {"claimed": False, "secondClaim": False}
_DIGESTS: dict[str, bytes] = {"key": _digest(KEY)}
_SESSION: dict[str, Path | None] = {"path": None}
TICKETS: dict[str, float] = {}


def stdout_mode() -> bool:
    return os.environ.get(STDOUT_ENV) == "1"


def _same(given, digest: bytes) -> bool:
    return isinstance(given, str) and bool(given) and len(given) <= CODE_MAX and hmac.compare_digest(_digest(given), digest)


def valid(value) -> bool:
    return _same(value, _DIGESTS["key"])


def require(request: Request) -> None:
    if not valid(request.headers.get(HEADER)):
        raise HTTPException(403, REFUSED)


def _record_mac(key_digest: bytes) -> str:
    return hmac.new(CLAIM_CODE.encode("utf-8"), SESSION_FILE.encode("ascii") + b"\n" + key_digest, hashlib.sha256).hexdigest()


def _read_private(target: Path) -> str:
    fd = os.open(target, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_size > SESSION_MAX:
            raise ValueError("not a session record")
        if os.name != "nt" and (st.st_uid != os.getuid() or st.st_mode & 0o077):
            raise ValueError("session record is not private")
        with os.fdopen(fd, "r", encoding="utf-8") as handle:
            fd = -1
            return handle.read(SESSION_MAX)
    finally:
        if fd >= 0:
            os.close(fd)


def _save() -> None:
    target = _SESSION["path"]
    if target is None or not STATE["claimed"]:
        return
    record = {"key": _DIGESTS["key"].hex(), "mac": _record_mac(_DIGESTS["key"])}
    temp = target.with_name(f".{SESSION_FILE}.{secrets.token_hex(6)}")
    try:
        fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(record, handle)
        os.replace(temp, target)
    except OSError:
        temp.unlink(missing_ok=True)


def restore(data: Path) -> bool:
    if not _CLAIM_GIVEN or stdout_mode():
        return False
    target = Path(data) / SESSION_FILE
    _SESSION["path"] = target
    try:
        record = json.loads(_read_private(target))
        key = bytes.fromhex(record["key"])
        if len(key) != 32 or not hmac.compare_digest(str(record["mac"]), _record_mac(key)):
            target.unlink(missing_ok=True)
            return False
        _DIGESTS["key"] = key
    except (OSError, ValueError, KeyError, TypeError):
        return False
    STATE["claimed"] = True
    return True


def claim_printable() -> bool:
    if stdout_mode():
        return False
    if os.environ.get(CLAIM_PRINT_ENV) == "1":
        return True
    try:
        return sys.stderr.isatty()
    except (AttributeError, ValueError):
        return False


def claim_line(base: str) -> str:
    return f"{CLAIM_LINE}{base}/#claim={CLAIM_CODE}"


def announce(base: str) -> bool:
    if not claim_printable():
        return False
    print(claim_line(base), file=sys.stderr, flush=True)
    return True


def claim(code=None) -> str | None:
    if not _same(code, _digest(CLAIM_CODE)):
        return None
    if STATE["claimed"]:
        STATE["secondClaim"] = True
        return None
    STATE["claimed"] = True
    _save()
    return KEY


def code_matches(code) -> bool:
    return _same(code, _digest(CLAIM_CODE))


def ticket() -> str:
    now = time.monotonic()
    for old in [t for t, at in TICKETS.items() if now - at > TICKET_LIFE]:
        TICKETS.pop(old, None)
    value = secrets.token_urlsafe(24)
    TICKETS[value] = now
    return value


def ticket_live(value) -> bool:
    at = TICKETS.get(value) if isinstance(value, str) and value else None
    return at is not None and time.monotonic() - at <= TICKET_LIFE


def spend(value) -> bool:
    if not isinstance(value, str) or not value:
        return False
    at = TICKETS.pop(value, None)
    return at is not None and time.monotonic() - at <= TICKET_LIFE


def signing_key() -> str:
    return base64.urlsafe_b64encode(SIGNING_KEY).decode("ascii").rstrip("=")


def canonical_query(query: str) -> str:
    pairs = sorted([k, v] for k, v in parse_qsl(query, keep_blank_values=True) if k not in SIGNATURE_PARAMS)
    return json.dumps(pairs, ensure_ascii=False, separators=(",", ":"))


def sign(path: str, exp: int, query: str = "") -> str:
    message = f"{int(exp)}\n{path}\n{canonical_query(query)}".encode("utf-8")
    mac = hmac.new(SIGNING_KEY, message, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(mac).decode("ascii").rstrip("=")


class HideSignatures(logging.Filter):
    PATTERN = re.compile(r"([?&](?:fps|ticket)=)[^&\s]*")

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple):
            record.args = tuple(self.PATTERN.sub(r"\1-", a) if isinstance(a, str) else a for a in record.args)
        return True


logging.getLogger("uvicorn.access").addFilter(HideSignatures())


def _query(scope, name: str) -> str | None:
    found = parse_qs(scope.get("query_string", b"").decode("latin-1")).get(name)
    return found[0] if found else None


def _signed_read(scope, path: str) -> bool:
    if not any(rule.fullmatch(path) for rule in SIGNED_READS):
        return False
    try:
        exp = int(_query(scope, "fpx") or "")
    except ValueError:
        return False
    given = _query(scope, "fps") or ""
    now = time.time()
    if not (now <= exp <= now + SIGNED_MAX) or not given or not given.isascii():
        return False
    raw = scope.get("query_string", b"").decode("latin-1")
    return hmac.compare_digest(sign(path, exp, raw).encode("ascii"), given.encode("ascii"))


def normal(path: str) -> str:
    clean = posixpath.normpath("/" + path.lstrip("/")) if path else "/"
    return "/" + clean.lstrip("/")


def _under(path: str, prefix: str) -> bool:
    return path == prefix or path.startswith(prefix + "/")


def is_agent_path(path: str) -> bool:
    return any(_under(path, p) for p in AGENT_PATHS)


def guarded(path: str) -> bool:
    return _under(path, "/api") or is_agent_path(path)


def _headers(scope) -> dict[str, str]:
    return {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}


def bearer(headers: dict[str, str]) -> str | None:
    scheme, _, value = headers.get("authorization", "").partition(" ")
    return value.strip() if scheme.lower() == "bearer" and value.strip() else None


class WindowKeyGuard:
    def __init__(self, app, tab_token: Callable[[dict[str, str]], bool] | None = None) -> None:
        self.app = app
        self.tab_token = tab_token

    def _open(self, scope, raw: str, path: str) -> bool:
        method = scope.get("method")
        if method == "OPTIONS" or (raw == path and raw in OPEN):
            return True
        if method not in READS or raw != path:
            return False
        return raw.startswith(EXTENSION_FILES) or any(rule.fullmatch(raw) for rule in OPEN_READS)

    def caller(self, scope, path: str) -> str | None:
        headers = _headers(scope)
        method = scope.get("method")
        if valid(headers.get(HEADER)):
            return "window"
        if is_agent_path(path):
            from app.core import agent_key

            if agent_key.valid(bearer(headers)):
                return "agent"
            if self.tab_token is not None and self.tab_token(headers):
                return "tab"
            return None
        if method == "POST" and any(rule.fullmatch(path) for rule in AGENT_RUNS):
            from app.core import agent_key

            return "agent" if agent_key.valid(bearer(headers)) else None
        if method not in READS:
            return None
        if _signed_read(scope, path):
            return "signed"
        if path in TICKETED and ticket_live(_query(scope, "ticket")):
            return "ticket"
        if any(_under(path, p) for p in AGENT_READS):
            from app.core import agent_key

            if agent_key.valid(bearer(headers)):
                return "agent"
        return None

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        raw = str(scope.get("path", ""))
        path = normal(raw)
        if not guarded(path) or self._open(scope, raw, path):
            await self.app(scope, receive, send)
            return
        who = self.caller(scope, path) if raw == path else None
        if who is not None:
            await self.app({**scope, CALLER: who}, receive, send)
            return
        body = json.dumps({"detail": AGENT_REFUSED if is_agent_path(path) else REFUSED}).encode("utf-8")
        await send({"type": "http.response.start", "status": 403, "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
        await send({"type": "http.response.body", "body": body})
