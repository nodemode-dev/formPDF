from __future__ import annotations

import base64
import json
import os
import re
import threading
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from app.core import config

OFF = "off"
AGENT = "agent"
OWN = (OFF, AGENT)
ANTHROPIC_VERSION = "2023-06-01"
KEYCHAIN_SERVICE = "FormPDF AI providers"
ANDROID_ALIAS = "formpdf-provider-keys"
TIMEOUT = 180
PLAIN_ID = re.compile(r"^[A-Za-z0-9-]{1,48}$")
LOOPBACK = re.compile(r"^(127\.0\.0\.1|localhost|\[::1\])(:\d+)?$")


@dataclass(frozen=True)
class Preset:
    id: str
    name: str
    base_url: str
    local: bool


PRESETS = (
    Preset("opencode-zen", "OpenCode", "https://opencode.ai/inference/openai/v1", False),
    Preset("opencode-go", "OpenCode Go", "https://opencode.ai/zen/go/v1", False),
    Preset("anthropic", "Anthropic", "https://api.anthropic.com/v1", False),
    Preset("openai", "OpenAI", "https://api.openai.com/v1", False),
    Preset("xai", "xAI", "https://api.x.ai/v1", False),
    Preset("google", "Google", "https://generativelanguage.googleapis.com/v1beta/openai", False),
    Preset("openrouter", "OpenRouter", "https://openrouter.ai/api/v1", False),
    Preset("ollama", "Ollama", "http://127.0.0.1:11434/v1", True),
    Preset("lmstudio", "LM Studio", "http://127.0.0.1:1234/v1", True),
)
OPENCODE_INFERENCE = "https://opencode.ai/inference/"
OPENCODE_URLS = {"/models": "https://opencode.ai/inference/v1/models", "/messages": "https://opencode.ai/inference/anthropic/v1/messages"}
LEGACY = {"anthropic": ("anthropic", "claude-sonnet-5-5"), "openai": ("openai", "gpt-4.1-mini"), "local": ("ollama", "llama3.1")}
_lock = threading.RLock()
_held: dict[str, str] = {}
_asked = {"once": False}
ADOPTED = ".adopted"
_models: dict[str, list[dict]] = {}


class ProviderError(ValueError):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def moved(e: urllib.error.HTTPError) -> str:
    if not 300 <= e.code < 400:
        return ""
    target = urllib.parse.urljoin(e.url, e.headers.get("Location") or "")
    return f"the address redirects to {urllib.parse.urlsplit(target).hostname}; set that address if it is right"


def preset(pid: str) -> Preset | None:
    return next((p for p in PRESETS if p.id == pid), None)


def key_ref(pid: str) -> str:
    return f"provider:{pid}"


def _entry(p: Preset) -> dict:
    return {"id": p.id, "kind": "preset", "name": p.name, "base_url": p.base_url, "model": "", "key_ref": key_ref(p.id)}


def is_local(entry: dict) -> bool:
    known = preset(str(entry.get("id")))
    return entry.get("kind") == "custom" or bool(known and known.local)


def host(entry: dict) -> str:
    return re.sub(r"^https?://([^/]+).*$", r"\1", str(entry.get("base_url") or ""))


def loopback(entry: dict) -> bool:
    return bool(LOOPBACK.match(host(entry)))


def normalised(raw: object) -> dict:
    data = raw if isinstance(raw, dict) else {}
    seen: list[str] = []
    out: list[dict] = []
    for p in data.get("list") or []:
        if not isinstance(p, dict):
            continue
        pid = str(p.get("id") or "")
        known = preset(pid)
        if not PLAIN_ID.match(pid) or pid in seen or pid in OWN or (p.get("kind") != "custom" and not known):
            continue
        seen.append(pid)
        row = {"id": pid, "kind": "custom", "name": str(p.get("name") or "").strip()[:80] or "My provider",
               "base_url": str(p.get("base_url") or "").strip().rstrip("/"), "model": str(p.get("model") or "").strip()[:200], "key_ref": key_ref(pid)}
        if known:
            row["kind"], row["name"] = "preset", known.name
            if not known.local or not row["base_url"]:
                row["base_url"] = known.base_url
        out.append(row)
    order = {p.id: i for i, p in enumerate(PRESETS)}
    out.extend(_entry(p) for p in PRESETS if p.id not in seen)
    out.sort(key=lambda e: (e["kind"] != "preset", order.get(e["id"], 0)))
    active = str(data.get("active") or OFF)
    return {"active": active if active in OWN or any(e["id"] == active for e in out) else OFF, "list": out}


def _plain_path() -> Path:
    return config.data_dir() / "ai-keys.json"


def _sealed_path() -> Path:
    return config.data_dir() / "ai-keys.sealed"


def _seal_key_path() -> Path:
    return config.data_dir() / "ai-keys.seal"


def _write_private(path: Path, data: bytes) -> None:
    tmp = path.with_name(path.name + ".tmp")
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as fh:
        fh.write(data)
    tmp.replace(path)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def _ring():
    if config.is_android():
        return None
    try:
        import keyring
        from keyring.backends import fail

        return None if isinstance(keyring.get_keyring(), fail.Keyring) else keyring
    except Exception:
        return None


def _android_cipher(iv: bytes | None):
    from java import jclass

    store = jclass("java.security.KeyStore").getInstance("AndroidKeyStore")
    store.load(None)
    if not store.containsAlias(ANDROID_ALIAS):
        props = jclass("android.security.keystore.KeyProperties")
        spec = jclass("android.security.keystore.KeyGenParameterSpec$Builder")(ANDROID_ALIAS, props.PURPOSE_ENCRYPT | props.PURPOSE_DECRYPT)
        spec = spec.setBlockModes([props.BLOCK_MODE_GCM]).setEncryptionPaddings([props.ENCRYPTION_PADDING_NONE]).build()
        maker = jclass("javax.crypto.KeyGenerator").getInstance(props.KEY_ALGORITHM_AES, "AndroidKeyStore")
        maker.init(spec)
        maker.generateKey()
    cipher_class = jclass("javax.crypto.Cipher")
    cipher = cipher_class.getInstance("AES/GCM/NoPadding")
    secret = store.getKey(ANDROID_ALIAS, None)
    if iv is None:
        cipher.init(cipher_class.ENCRYPT_MODE, secret)
    else:
        cipher.init(cipher_class.DECRYPT_MODE, secret, jclass("javax.crypto.spec.GCMParameterSpec")(128, iv))
    return cipher


def _file_key() -> bytes:
    try:
        got = _seal_key_path().read_bytes()
        if len(got) == 32:
            return got
    except OSError:
        pass
    made = os.urandom(32)
    _write_private(_seal_key_path(), made)
    return made


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _seal(plain: str) -> str:
    raw = plain.encode("utf-8")
    if config.is_android():
        cipher = _android_cipher(None)
        sealed = bytes(cipher.doFinal(raw))
        return f"k1:{_b64(bytes(cipher.getIV()))}:{_b64(sealed)}"
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    nonce = os.urandom(12)
    return f"f1:{_b64(nonce)}:{_b64(AESGCM(_file_key()).encrypt(nonce, raw, None))}"


def _unseal(token: str) -> str:
    try:
        kind, nonce, body = token.split(":", 2)
        iv, data = base64.b64decode(nonce), base64.b64decode(body)
        if kind == "k1" and config.is_android():
            return bytes(_android_cipher(iv).doFinal(data)).decode("utf-8")
        if kind == "f1":
            from cryptography.hazmat.primitives.ciphers.aead import AESGCM

            return AESGCM(_file_key()).decrypt(iv, data, None).decode("utf-8")
    except Exception:
        return ""
    return ""


def _sealed() -> dict:
    try:
        got = json.loads(_sealed_path().read_text(encoding="utf-8"))
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def _sealed_put(ref: str, value: str) -> None:
    items = _sealed()
    if value:
        items[ref] = _seal(value)
    elif ref in items:
        del items[ref]
    else:
        return
    _write_private(_sealed_path(), json.dumps(items).encode("utf-8"))


def _put(ref: str, value: str) -> None:
    ring = _ring()
    if ring is not None:
        try:
            if value:
                ring.set_password(KEYCHAIN_SERVICE, ref, value)
                if ring.get_password(KEYCHAIN_SERVICE, ref) == value:
                    _sealed_put(ref, "")
                    return
            else:
                try:
                    ring.delete_password(KEYCHAIN_SERVICE, ref)
                except Exception:
                    pass
        except Exception:
            pass
    _sealed_put(ref, value)


def _absorb(rename: dict | None = None) -> None:
    path = _plain_path()
    if not path.is_file():
        return
    try:
        plain = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        plain = {}
    for name, value in (plain.items() if isinstance(plain, dict) else []):
        ref = name if str(name).startswith("provider:") else key_ref((rename or {}).get(name) or LEGACY.get(name, ("", ""))[0])
        if value and ref != "provider:" and not _get(ref):
            _put(ref, str(value).strip()[:4096])
    path.unlink(missing_ok=True)


def _look(ref: str) -> tuple[str, bool]:
    ring, refused = _ring(), False
    if ring is not None:
        try:
            found = ring.get_password(KEYCHAIN_SERVICE, ref)
            if found:
                return found, False
        except Exception:
            refused = True
    token = _sealed().get(ref)
    value = _unseal(token) if isinstance(token, str) else ""
    return value, refused and not value


def _get(ref: str) -> str:
    return _look(ref)[0]


seal, unseal = _seal, _unseal


def _list_path() -> Path:
    return config.data_dir() / "keys.json"


def _listed() -> dict | None:
    try:
        found = json.loads(_list_path().read_text(encoding="utf-8"))
        return found if isinstance(found, dict) else {}
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        return {}


def _list(ref: str, value: str) -> None:
    now = dict(_listed() or {})
    was = dict(now)
    if value:
        _held[ref] = value
        now[ref] = {"last4": value[-4:] if len(value) >= 8 else ""}
    else:
        _held.pop(ref, None)
        now.pop(ref, None)
    if now != was or _listed() is None:
        _write_private(_list_path(), json.dumps(now).encode("utf-8"))


def _adopt() -> None:
    listed = _listed() or {}
    if _asked["once"] or listed.get(ADOPTED) is True:
        return
    _asked["once"] = True
    found = {}
    for entry in load()["list"]:
        if entry["key_ref"] in listed:
            continue
        value, refused = _look(entry["key_ref"])
        if refused:
            break
        if value:
            _held[entry["key_ref"]] = value
            found[entry["key_ref"]] = {"last4": value[-4:] if len(value) >= 8 else ""}
    else:
        found[ADOPTED] = True
    if found:
        _write_private(_list_path(), json.dumps({**found, **listed}).encode("utf-8"))


def key(entry: dict) -> str:
    ref = entry["key_ref"]
    with _lock:
        _absorb()
        _adopt()
        if ref not in _held:
            value, refused = _look(ref)
            if not refused:
                _list(ref, value)
        return _held.get(ref, "")


def has_key(entry: dict) -> bool:
    with _lock:
        _absorb()
        _adopt()
        return entry["key_ref"] in (_listed() or {})


def key_ends() -> dict[str, str]:
    return {ref.removeprefix("provider:"): v["last4"] for ref, v in (_listed() or {}).items() if isinstance(v, dict) and v.get("last4")}


def look() -> None:
    """The person opened the key settings: when the keychain refused the first look for older keys, asks once more."""
    with _lock:
        _absorb()
        _asked["once"] = False
        _adopt()


def set_key(pid: str, value: str | None) -> None:
    if not PLAIN_ID.match(pid) or pid in OWN:
        raise ProviderError(f"{pid!r} is not a provider")
    value = str(value or "").strip()
    if value and (any(c.isspace() for c in value) or len(value) > 4096):
        raise ProviderError("That does not look like an API key")
    with _lock:
        _absorb()
        _adopt()
        _put(key_ref(pid), value)
        _list(key_ref(pid), value)


def _migrate(stored: dict) -> dict:
    old = stored.get("ai") if isinstance(stored.get("ai"), dict) else {}
    data = normalised({})
    was = str(old.get("provider") or OFF)
    if was in OWN:
        data["active"] = was
    elif was in LEGACY:
        pid, model = LEGACY[was]
        base = str(old.get("base") or "").strip().rstrip("/")
        if was == "local" and re.search(r":1234(/|$)", base):
            pid = "lmstudio"
        entry = next(e for e in data["list"] if e["id"] == pid)
        entry["model"] = str(old.get("model") or model)
        if was == "local" and base:
            entry["base_url"] = base
        data["active"] = pid
    with _lock:
        _absorb({"local": "lmstudio"} if data["active"] == "lmstudio" else None)
    rest = {k: v for k, v in old.items() if k in ("imageModel", "imageBase")}
    config.write_settings({"providers": data, "ai": rest})
    return data


def load() -> dict:
    stored = config.read_settings()
    if not isinstance(stored.get("providers"), dict):
        return _migrate(stored)
    return normalised(stored["providers"])


def save(data: dict) -> dict:
    data = normalised(data)
    for e in data["list"]:
        allowed = e["base_url"].startswith("https://") or (is_local(e) and e["base_url"].startswith("http://"))
        if e["base_url"] and not allowed:
            raise ProviderError(f"{e['name']}'s address starts with https:// (or http:// for a server on your own computer or network)")
    config.write_settings({"providers": data})
    return data


def find(data: dict, pid: str | None = None) -> dict | None:
    want = pid or data.get("active")
    return next((e for e in data["list"] if e["id"] == want), None)


def new_custom_id(data: dict) -> str:
    n = 1
    while any(e["id"] == f"custom-{n}" for e in data["list"]):
        n += 1
    return f"custom-{n}"


def _request(entry: dict, method: str, path: str, body: dict | None = None, timeout: float = TIMEOUT) -> dict:
    base = str(entry.get("base_url") or "").rstrip("/")
    if not re.match(r"https?://", base):
        raise ProviderError(f"{entry['name']} has no server address; set it in Preferences > AI")
    secret = key(entry)
    direct = loopback(entry)
    if secret and not base.startswith("https://") and not direct and not is_local(entry):
        raise ProviderError(f"formpdf sends {entry['name']}'s key only over https://")
    headers = {"Content-Type": "application/json", "Accept": "application/json", "User-Agent": f"formpdf/{config.VERSION}"}
    if entry["id"] == "anthropic" or path == "/messages":
        headers["anthropic-version"] = ANTHROPIC_VERSION
    if secret:
        if entry["id"] == "anthropic":
            headers["x-api-key"] = secret
        else:
            headers["Authorization"] = f"Bearer {secret}"
            if path == "/messages":
                headers["x-api-key"] = secret
    data = json.dumps(body).encode("utf-8") if body is not None else None
    url = OPENCODE_URLS.get(path, base + path) if entry["id"] == "opencode-zen" and base.startswith(OPENCODE_INFERENCE) else base + path
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    opener = urllib.request.build_opener(NoRedirect, urllib.request.ProxyHandler({})) if direct else urllib.request.build_opener(NoRedirect)
    where = host(entry)
    try:
        with opener.open(req, timeout=timeout) as res:
            raw = res.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        if moved(e):
            raise ProviderError(f"{entry['name']}: {moved(e)}") from None
        detail = e.read().decode("utf-8", "replace")[:400]
        try:
            j = json.loads(detail)
            err = j.get("error") if isinstance(j, dict) else None
            detail = str((err.get("message") if isinstance(err, dict) else err) or j.get("message") or detail) if isinstance(j, dict) else detail
        except ValueError:
            pass
        raise ProviderError(f"{entry['name']} refused the request ({e.code}): {detail[:300]}") from None
    except urllib.error.URLError as e:
        raise ProviderError(f"Could not reach {entry['name']} at {where}: {e.reason}") from None
    except TimeoutError:
        raise ProviderError(f"{entry['name']} did not answer within {int(timeout)} seconds") from None
    except OSError as e:
        raise ProviderError(f"Could not reach {entry['name']} at {where}: {e}") from None
    try:
        got = json.loads(raw)
    except ValueError:
        raise ProviderError(f"{entry['name']} at {where} answered with something other than JSON") from None
    return got if isinstance(got, dict) else {"data": got}


def _says_messages(row: dict) -> bool:
    api = row.get("api")
    if row.get("recommended_api") == "messages" or (isinstance(api, dict) and "messages" in api) or api == "messages":
        return True
    return any("anthropic" in str(row.get(k) or "").lower() for k in ("owned_by", "provider", "type", "format", "npm"))


def models(entry: dict) -> list[dict]:
    body = _request(entry, "GET", "/models", timeout=20)
    rows = body.get("data") or body.get("models") or []
    out: dict[str, dict] = {}
    for m in rows if isinstance(rows, list) else []:
        if not isinstance(m, dict):
            continue
        mid = str(m.get("id") or m.get("name") or "").removeprefix("models/")
        if mid:
            out[mid] = {"id": mid, "messages": entry["id"] == "anthropic" or _says_messages(m)}
    listed = sorted(out.values(), key=lambda m: m["id"])
    _models[entry["base_url"]] = listed
    return listed


def answers(entry: dict, timeout: float = 2.0) -> bool:
    try:
        _request(entry, "GET", "/models", timeout=timeout)
        return True
    except ProviderError:
        return False


def wire(entry: dict, model: str) -> str:
    if entry["id"] == "anthropic":
        return "messages"
    if entry["id"] != "opencode-zen":
        return "chat"
    if model.startswith("gpt-"):
        return "responses"
    listed = _models.get(entry["base_url"])
    if listed is None:
        try:
            listed = models(entry)
        except ProviderError:
            listed = []
    return "messages" if any(m["id"] == model and m["messages"] for m in listed) else "chat"


def complete(entry: dict, system: str, text: str, *, png_b64: str | None = None, max_tokens: int = 2000) -> str:
    model = str(entry.get("model") or "")
    if not model:
        raise ProviderError(f"Choose a model for {entry['name']} in Preferences > AI")
    how = wire(entry, model)
    if how == "messages":
        content: list[dict] = ([{"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": png_b64}}] if png_b64 else []) + [{"type": "text", "text": text}]
        j = _request(entry, "POST", "/messages", {"model": model, "max_tokens": max_tokens, "system": system, "messages": [{"role": "user", "content": content}]})
        return "".join(part.get("text", "") for part in j.get("content") or [] if isinstance(part, dict) and part.get("type") == "text").strip()
    if how == "responses":
        parts: list[dict] = ([{"type": "input_image", "image_url": f"data:image/png;base64,{png_b64}"}] if png_b64 else []) + [{"type": "input_text", "text": text}]
        j = _request(entry, "POST", "/responses", {"model": model, "instructions": system, "max_output_tokens": max_tokens, "input": [{"role": "user", "content": parts}]})
        said = [c.get("text", "") for o in j.get("output") or [] if isinstance(o, dict) and o.get("type") == "message"
                for c in o.get("content") or [] if isinstance(c, dict) and c.get("type") in ("output_text", "text")]
        return "".join(said).strip() or str(j.get("output_text") or "").strip()
    user: object = ([{"type": "image_url", "image_url": {"url": f"data:image/png;base64,{png_b64}"}}, {"type": "text", "text": text}] if png_b64 else text)
    j = _request(entry, "POST", "/chat/completions", {"model": model, "max_tokens": max_tokens, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]})
    try:
        return str(j["choices"][0]["message"]["content"] or "").strip()
    except (KeyError, IndexError, TypeError):
        raise ProviderError(f"{entry['name']} answered in a form formpdf does not read") from None


def post(entry: dict, path: str, body: dict) -> dict:
    return _request(entry, "POST", path, body)
