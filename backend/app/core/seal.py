import hashlib
import hmac
import json
import secrets

SERVICE = "FormPDF"
ACCOUNT = "settings-seal"
FIELD = "seal"
SHAPE_ACCOUNT = "settings-seal-shape"
SHAPE = "2"
NOTE = "sealNote"
PATHS = ("claudeBin", "codexBin", "cursorBin", "antigravityBin", "grokBin")
WORDS = ("claudeFolder", "claudeFirstMessage")
LATER = ("codexBin", "cursorBin", "antigravityBin", "grokBin") + WORDS
SEALED = ("outsideAgents", "agentsAllowed") + PATHS + WORDS
_CACHE: dict = {"tried": False, "available": False, "key": None, "shape": None}


def reset() -> None:
    _CACHE.update(tried=False, available=False, key=None, shape=None)


def _load(create: bool) -> bytes | None:
    if _CACHE["tried"] and (_CACHE["key"] is not None or not _CACHE["available"] or not create):
        return _CACHE["key"]
    _CACHE["tried"] = True
    try:
        import keyring

        stored = keyring.get_password(SERVICE, ACCOUNT)
        if not stored and create:
            keyring.set_password(SERVICE, ACCOUNT, secrets.token_hex(32))
            stored = keyring.get_password(SERVICE, ACCOUNT)
        key = bytes.fromhex(stored) if stored else None
    except Exception:
        _CACHE.update(available=False, key=None)
        return None
    _CACHE.update(available=True, key=key)
    return key


def available() -> bool:
    _load(False)
    return _CACHE["available"]


def _digest(values: dict, key: bytes, keys: tuple) -> str:
    body = json.dumps({k: values.get(k) for k in keys if k not in LATER or values.get(k)}, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hmac.new(key, body.encode("utf-8"), hashlib.sha256).hexdigest()


def digest(values: dict, key: bytes) -> str:
    return _digest(values, key, SEALED)


def _matches(mark, expected: str) -> bool:
    return isinstance(mark, str) and hmac.compare_digest(mark, expected)


def _filled(values: dict, keys: tuple) -> bool:
    return any(str(values.get(k) or "").strip() for k in keys)


def _access_loosened(values: dict) -> bool:
    return values.get("outsideAgents") == "allowed" or bool(values.get("agentsAllowed")) or _filled(values, PATHS)


def loosened(values: dict) -> bool:
    return _access_loosened(values) or _filled(values, WORDS)


def effective(stored: dict) -> dict:
    out = {k: v for k, v in stored.items() if k != FIELD}
    key = _load(False)
    if not _CACHE["available"]:
        return {**out, "seal": "unavailable", "sealBroken": False}
    mark = stored.get(FIELD)
    if key is not None and _matches(mark, digest(stored, key)):
        return {**out, "seal": "ok", "sealBroken": False}
    if not loosened(stored):
        return {**out, "seal": "unsealed", "sealBroken": False}
    out.update(outsideAgents="blocked" if stored.get("outsideAgents") == "blocked" else "ask", agentsAllowed=False, **{k: "" for k in PATHS + WORDS})
    return {**out, "seal": "broken", "sealBroken": True}


def upgraded() -> bool:
    if _CACHE["shape"] is None:
        try:
            import keyring

            _CACHE["shape"] = keyring.get_password(SERVICE, SHAPE_ACCOUNT) == SHAPE
        except Exception:
            _CACHE["shape"] = True
    return _CACHE["shape"]


def mark_upgraded() -> bool:
    _CACHE["shape"] = True
    try:
        import keyring

        keyring.set_password(SERVICE, SHAPE_ACCOUNT, SHAPE)
        return keyring.get_password(SERVICE, SHAPE_ACCOUNT) == SHAPE
    except Exception:
        return False


def _ask_once(stored: dict) -> dict:
    if stored.get("outsideAgents") == "blocked":
        return {**stored, "agentsAllowed": False}
    if stored.get("outsideAgents") == "allowed" or stored.get("agentsAllowed"):
        return {**stored, "outsideAgents": "ask", "agentsAllowed": False, NOTE: "words"}
    return stored


def upgrade(stored: dict) -> dict | None:
    if not available() or upgraded() or not _filled(stored, WORDS):
        return None
    key = _load(False)
    mark = stored.get(FIELD)
    if key is not None and _matches(mark, digest(stored, key)):
        return None
    if key is not None and _matches(mark, _digest(stored, key, tuple(k for k in SEALED if k not in WORDS))):
        return sign(_ask_once(stored))
    if mark is None and not _access_loosened(stored):
        return sign(stored)
    return None


def vouch(text: str) -> str | None:
    key = _load(True)
    return hmac.new(key, text.encode("utf-8"), hashlib.sha256).hexdigest() if key is not None else None


def vouched(text: str, mark) -> bool:
    key = _load(False)
    if not _CACHE["available"]:
        return True
    return key is not None and isinstance(mark, str) and hmac.compare_digest(mark, hmac.new(key, text.encode("utf-8"), hashlib.sha256).hexdigest())


def sign(merged: dict) -> dict:
    key = _load(True)
    if key is None:
        return {k: v for k, v in merged.items() if k != FIELD}
    return {**merged, FIELD: digest(merged, key)}
