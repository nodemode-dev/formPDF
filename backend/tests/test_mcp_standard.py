import base64
import hashlib
import hmac
import json
import logging
import os
import stat
import sys
import threading
import time
from pathlib import Path

import pytest

from _pdfs import three_pages
from conftest import ENGINE_PORT, MCP_PATH, REPO, WS_PATH, set_policy, tool_catalogue

HINTS = ("readOnlyHint", "destructiveHint", "idempotentHint", "openWorldHint")
OUTSIDE = "outside the folders agents may use"


@pytest.fixture(autouse=True)
def fresh_consent():
    from app.core import config
    from app.routers import mcp

    def reset():
        mcp._declined.clear()
        getattr(mcp, "ALWAYS_TOOLS", set()).clear()
        config.write_settings({"agentFolders": [], "outsideAgents": "ask", "agentsAllowed": False})

    reset()
    yield
    reset()


@pytest.fixture()
def token():
    from app.core import agent_key, config

    agent_key.ensure(config.data_dir())
    return agent_key.read(config.data_dir())


def rpc(client, method, params=None, headers=None, rid=1):
    r = client.post(MCP_PATH, json={"jsonrpc": "2.0", "id": rid, "method": method, "params": params or {}}, headers=headers or {})
    assert r.status_code == 200, r.text
    return r


def call_tool(client, name, args, headers=None):
    first = rpc(client, "initialize", {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "standard-test", "version": "1"}}, headers)
    hdrs = {**(headers or {}), "mcp-session-id": first.headers["mcp-session-id"]}
    return rpc(client, "tools/call", {"name": name, "arguments": args}, hdrs, rid=2).json()["result"]


def tool_text(result):
    return " ".join(c.get("text", "") for c in result.get("content", []) if isinstance(c, dict))


def pdf_at(path: Path) -> Path:
    path.write_bytes(three_pages())
    return path


def agent_pdf(name="input.pdf") -> Path:
    from app.services import agent_paths

    return pdf_at(agent_paths.agent_dir() / name)


def allow_all():
    set_policy("allowed")


def canonical(query: str) -> str:
    from urllib.parse import parse_qsl

    pairs = sorted([k, v] for k, v in parse_qsl(query, keep_blank_values=True) if k not in ("fpx", "fps"))
    return json.dumps(pairs, ensure_ascii=False, separators=(",", ":"))


def signed(path: str, exp: int | None = None, sign_as: str | None = None, key: bytes | None = None) -> str:
    from app.core import window_key

    exp = int(time.time()) + 300 if exp is None else exp
    bare_path, _, query = path.partition("?")
    digest = hmac.new(key if key is not None else window_key.SIGNING_KEY, f"{exp}\n{sign_as or bare_path}\n{canonical(query)}".encode(), hashlib.sha256).digest()
    sig = base64.urlsafe_b64encode(digest).decode().rstrip("=")
    return f"{bare_path}?{query + '&' if query else ''}fpx={exp}&fps={sig}"


SIGNED_READS = ["/api/pdf/d0000000/render/1?scale=1.000", "/api/pdf/d0000000/file", "/api/pdf/d0000000/webfont?page=1&name=F1",
                "/api/pdf/d0000000/items/under?page=1&scale=2", "/api/media/img_00000000", "/api/chat/image/x.png", "/api/plugins/p/window.js"]
WINDOW_READS = ["/api/settings", "/api/capabilities", "/api/recent", "/api/pdf/d0000000/text", "/api/pdf/d0000000/info", "/api/lists", "/api/terminals",
                "/api/chat/state", "/api/mcp/status", "/api/ai/settings", "/api/plugins", "/api/extensions", "/api/notices"]


@pytest.mark.parametrize("path", WINDOW_READS)
def test_reads_of_documents_and_settings_need_the_window(bare, path):
    assert bare.get(path).status_code == 403


@pytest.mark.parametrize("path", SIGNED_READS)
def test_a_signed_url_lets_pages_pictures_and_files_load(bare, path):
    assert bare.get(signed(path)).status_code != 403
    assert bare.get(path).status_code == 403


@pytest.mark.parametrize("path", WINDOW_READS)
def test_a_signed_url_never_opens_settings_or_json_reads(bare, path):
    assert bare.get(signed(path)).status_code == 403


def test_a_signature_is_bound_to_its_path_and_query(bare):
    assert bare.get(signed("/api/media/img_00000000", sign_as="/api/media/img_11111111")).status_code == 403
    url = signed("/api/pdf/d0000000/render/1?scale=1.000")
    assert bare.get(url.replace("scale=1.000", "scale=9.000")).status_code == 403
    assert bare.get(url + "&fmt=jpg").status_code == 403


def test_a_signed_url_expires_and_cannot_be_made_long_lived(bare):
    from app.core import window_key

    now = int(time.time())
    assert bare.get(signed("/api/media/img_00000000", exp=now - 1)).status_code == 403
    assert bare.get(signed("/api/media/img_00000000", exp=now + window_key.SIGNED_MAX + 60)).status_code == 403


def test_a_signed_url_never_unlocks_a_write(bare):
    assert bare.post(signed("/api/settings"), json={"author": "x"}).status_code == 403
    assert bare.post(signed("/api/pdf/d0000000/file"), json={}).status_code == 403


def test_a_signature_with_odd_characters_is_refused_not_an_error(bare):
    assert bare.get(f"/api/media/img_00000000?fpx={int(time.time()) + 300}&fps=%C3%A9").status_code == 403


def test_the_server_signature_matches_the_window():
    from app.core import window_key

    url = signed("/api/media/img_00000000?b=2&a=1", exp=1700000000)
    assert url.endswith("fps=" + window_key.sign("/api/media/img_00000000", 1700000000, "b=2&a=1"))


def test_the_signing_key_is_given_only_to_the_window(client, bare, token):
    assert bare.post("/api/window/signing-key").status_code == 403
    assert bare.post("/api/window/signing-key", headers={"authorization": f"Bearer {token}"}).status_code == 403
    got = client.post("/api/window/signing-key")
    assert got.status_code == 200
    key = base64.urlsafe_b64decode(got.json()["key"] + "==")
    assert bare.get(signed("/api/media/img_00000000", key=key)).status_code != 403


def test_the_saved_session_cannot_sign_urls(tmp_path, monkeypatch):
    from app.core import window_key

    monkeypatch.setattr(window_key, "_SESSION", {"path": tmp_path / window_key.SESSION_FILE})
    monkeypatch.setattr(window_key, "STATE", {"claimed": True, "secondClaim": False})
    window_key._save()
    record = json.loads((tmp_path / window_key.SESSION_FILE).read_text())
    for value in record.values():
        assert window_key.SIGNING_KEY.hex() not in value
        path, _, query = signed("/api/media/img_00000000", key=bytes.fromhex(value)).partition("?")
        assert not window_key._signed_read({"path": path, "query_string": query.encode(), "method": "GET"}, path)


def test_the_access_log_never_shows_a_signature():
    from app.core import window_key

    record = logging.LogRecord("uvicorn.access", logging.INFO, "", 0, '%s - "%s %s HTTP/%s" %d', ("127.0.0.1:1", "GET", "/api/media/x?fpx=1&fps=SECRETSIG", "1.1", 200), None)
    window_key.HideSignatures().filter(record)
    assert "SECRETSIG" not in record.getMessage()


def test_health_version_and_fonts_stay_open(bare):
    assert bare.get("/api/health").status_code == 200
    assert bare.get("/api/version").status_code == 200
    assert bare.get("/api/fonts/Inter-Regular.ttf").status_code != 403


def test_an_odd_spelling_of_a_path_is_refused(bare):
    assert bare.get("/api//settings").status_code == 403
    assert bare.get("/api/fonts/../settings").status_code in (403, 404)


def test_the_mcp_path_needs_a_key(bare, token):
    ping = {"jsonrpc": "2.0", "id": 1, "method": "ping", "params": {}}
    headers = {"mcp-protocol-version": "2025-11-25"}
    refused = bare.post("/mcp", json=ping, headers=headers)
    assert refused.status_code == 403 and "agent key" in refused.json()["detail"]
    assert bare.post("/mcp", json=ping, headers={**headers, "authorization": "Bearer " + "x" * 43}).status_code == 403
    assert bare.post("/mcp", json=ping, headers={**headers, "authorization": f"Bearer {token}"}).status_code == 200


def test_the_agent_key_reaches_mcp_and_commands_only(bare, token):
    auth = {"authorization": f"Bearer {token}"}
    assert bare.get("/api/commands", headers=auth).status_code == 200
    for method, path, body in (("GET", "/api/settings", None), ("POST", "/api/settings", {"outsideAgents": "allowed"}), ("GET", "/api/recent", None),
                               ("POST", "/api/window/ticket", {}), ("POST", "/api/commands/catalogue", {"commands": []}), ("POST", "/api/terminals", {}),
                               ("GET", "/api/pdf/d0000000/text", None)):
        assert bare.request(method, path, json=body, headers=auth).status_code == 403, (method, path)


def test_the_agent_key_is_a_private_file_and_kept_only_as_a_hash(tmp_path):
    from app.core import agent_key

    saved = dict(agent_key._STATE)
    try:
        path = agent_key.issue(tmp_path)
        value = agent_key.read(tmp_path)
        assert value and agent_key.valid(value) and not agent_key.valid(value + "x") and not agent_key.valid("")
        if os.name != "nt":
            assert stat.S_IMODE(os.stat(path).st_mode) == 0o600
        assert value not in repr(agent_key._STATE)
        agent_key.withdraw()
        assert not path.exists() and not agent_key.valid(value)
    finally:
        agent_key._STATE.update(saved)


def test_the_window_key_is_not_handed_to_the_first_caller(bare, monkeypatch):
    from app.core import window_key

    monkeypatch.setenv(window_key.CLAIM_PRINT_ENV, "1")
    monkeypatch.setitem(window_key.STATE, "claimed", False)
    for body in (None, {}, {"code": ""}, {"code": "x" * 24}):
        r = bare.post("/api/window/key", json=body) if body is not None else bare.post("/api/window/key")
        assert r.status_code in (403, 404) and window_key.KEY not in r.text
    assert window_key.STATE["claimed"] is False


def test_an_engine_with_no_terminal_hands_out_no_window_key(bare, monkeypatch):
    from app.core import window_key

    monkeypatch.delenv(window_key.CLAIM_PRINT_ENV, raising=False)
    monkeypatch.setattr(window_key.sys.stderr, "isatty", lambda: False, raising=False)
    monkeypatch.setitem(window_key.STATE, "claimed", False)
    assert bare.post("/api/window/key", json={"code": window_key.CLAIM_CODE}).status_code == 404


def test_the_claim_address_is_printed_only_where_a_person_reads_it(monkeypatch, capsys):
    from app.core import window_key

    monkeypatch.delenv(window_key.CLAIM_PRINT_ENV, raising=False)
    monkeypatch.setattr(window_key.sys.stderr, "isatty", lambda: False, raising=False)
    assert window_key.announce("http://127.0.0.1:1") is False
    assert window_key.CLAIM_CODE not in capsys.readouterr().err
    monkeypatch.setenv(window_key.CLAIM_PRINT_ENV, "1")
    assert window_key.announce("http://127.0.0.1:1") is True
    assert f"#claim={window_key.CLAIM_CODE}" in capsys.readouterr().err
    monkeypatch.setenv(window_key.STDOUT_ENV, "1")
    assert window_key.announce("http://127.0.0.1:1") is False


def test_the_claim_code_is_not_left_in_the_environment():
    from app.core import window_key

    assert os.environ.get(window_key.CLAIM_ENV) is None


def test_a_reload_keeps_the_window_and_the_claim_closed(tmp_path, monkeypatch):
    from app.core import window_key

    code = "reload-claim-code-0123456789"
    monkeypatch.setattr(window_key, "_CLAIM_GIVEN", code)
    monkeypatch.setattr(window_key, "CLAIM_CODE", code)
    monkeypatch.setattr(window_key, "STATE", {"claimed": False, "secondClaim": False})
    monkeypatch.setattr(window_key, "_DIGESTS", {"key": window_key._digest(window_key.KEY)})
    monkeypatch.setattr(window_key, "_SESSION", {"path": None})
    assert window_key.restore(tmp_path) is False
    key = window_key.claim(code)
    assert key and window_key.valid(key)
    saved = tmp_path / window_key.SESSION_FILE
    assert key not in saved.read_text()
    if os.name != "nt":
        assert stat.S_IMODE(os.stat(saved).st_mode) == 0o600
    monkeypatch.setattr(window_key, "STATE", {"claimed": False, "secondClaim": False})
    monkeypatch.setattr(window_key, "_DIGESTS", {"key": window_key._digest("a-new-process-key")})
    assert window_key.restore(tmp_path) is True
    assert window_key.valid(key)
    assert window_key.claim(code) is None


def _claimed_session(tmp_path, monkeypatch, code="planted-claim-code-0123456789"):
    from app.core import window_key

    monkeypatch.setattr(window_key, "_CLAIM_GIVEN", code)
    monkeypatch.setattr(window_key, "CLAIM_CODE", code)
    monkeypatch.setattr(window_key, "STATE", {"claimed": False, "secondClaim": False})
    monkeypatch.setattr(window_key, "_DIGESTS", {"key": window_key._digest(window_key.KEY)})
    monkeypatch.setattr(window_key, "_SESSION", {"path": None})
    window_key.restore(tmp_path)
    assert window_key.claim(code)
    monkeypatch.setattr(window_key, "STATE", {"claimed": False, "secondClaim": False})
    monkeypatch.setattr(window_key, "_DIGESTS", {"key": window_key._digest("a-new-process-key")})
    return window_key, tmp_path / window_key.SESSION_FILE, code


def test_the_session_record_holds_no_plain_digest_of_the_claim_code(tmp_path, monkeypatch):
    window_key, saved, code = _claimed_session(tmp_path, monkeypatch)
    assert window_key._digest(code).hex() not in saved.read_text()


def test_a_planted_session_record_does_not_restore(tmp_path, monkeypatch):
    window_key, saved, _ = _claimed_session(tmp_path, monkeypatch)
    record = json.loads(saved.read_text())
    record["key"] = window_key._digest("planted-key").hex()
    saved.write_text(json.dumps(record))
    os.chmod(saved, 0o600)
    assert window_key.restore(tmp_path) is False
    assert not window_key.valid("planted-key")


@pytest.mark.skipif(os.name == "nt", reason="file modes")
def test_a_session_record_others_can_read_is_not_restored(tmp_path, monkeypatch):
    window_key, saved, _ = _claimed_session(tmp_path, monkeypatch)
    os.chmod(saved, 0o644)
    assert window_key.restore(tmp_path) is False


def test_no_restore_without_a_claim_code(tmp_path, monkeypatch):
    window_key, saved, _ = _claimed_session(tmp_path, monkeypatch)
    monkeypatch.setattr(window_key, "_CLAIM_GIVEN", "")
    assert window_key.restore(tmp_path) is False


def test_a_stale_session_record_is_removed(tmp_path, monkeypatch):
    from app.core import window_key

    (tmp_path / window_key.SESSION_FILE).write_text(json.dumps({"key": "00" * 32, "mac": "00" * 32}))
    os.chmod(tmp_path / window_key.SESSION_FILE, 0o600)
    monkeypatch.setattr(window_key, "_CLAIM_GIVEN", "another-launcher-code-0001")
    monkeypatch.setattr(window_key, "CLAIM_CODE", "another-launcher-code-0001")
    monkeypatch.setattr(window_key, "STATE", {"claimed": False, "secondClaim": False})
    monkeypatch.setattr(window_key, "_SESSION", {"path": None})
    assert window_key.restore(tmp_path) is False
    assert not (tmp_path / window_key.SESSION_FILE).exists()


@pytest.mark.parametrize("tool", tool_catalogue(), ids=lambda t: t["name"])
def test_every_tool_has_a_title_four_boolean_hints_and_a_closed_schema(tool):
    notes = tool["annotations"]
    assert all(isinstance(notes.get(k), bool) for k in HINTS)
    assert not (notes["readOnlyHint"] and notes["destructiveHint"])
    assert tool["title"] and tool["title"] == notes["title"] and tool["title"] != tool["name"]
    assert tool["inputSchema"]["additionalProperties"] is False
    assert set(tool["inputSchema"]["required"]) <= set(tool["inputSchema"]["properties"])


def test_the_hint_helper_refuses_a_tool_that_leaves_one_out():
    from app.routers.mcp import _tool

    with pytest.raises(TypeError):
        _tool("x", "X", "d", {}, readOnlyHint=True, destructiveHint=False, idempotentHint=True)
    with pytest.raises(TypeError):
        _tool("x", "X", "d", {}, readOnlyHint=1, destructiveHint=False, idempotentHint=True, openWorldHint=False)
    with pytest.raises(ValueError):
        _tool("x", "X", "d", {}, readOnlyHint=True, destructiveHint=True, idempotentHint=True, openWorldHint=False)
    with pytest.raises(ValueError):
        _tool("x", "x", "d", {}, readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)
    with pytest.raises(ValueError):
        _tool("x", "X", "d", {}, ["y"], readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)


def test_the_hints_say_what_each_tool_does():
    hints = {t["name"]: t["annotations"] for t in tool_catalogue()}
    assert hints["undo"]["destructiveHint"] is False
    for name in ("pdf", "save", "run_command", "run_commands", "extension_command"):
        assert hints[name]["destructiveHint"] is True and hints[name]["readOnlyHint"] is False, name
    assert hints["pdf"]["openWorldHint"] is True
    assert hints["extract"]["readOnlyHint"] is False
    for name in ("get_context", "render_pages", "list_commands", "describe_command", "extensions_list"):
        assert hints[name]["readOnlyHint"] is True, name


def test_every_argument_a_pdf_action_reads_is_in_the_schema():
    import re

    from app.routers import mcp

    props = next(t for t in tool_catalogue() if t["name"] == "pdf")["inputSchema"]["properties"]
    source = (REPO / "backend" / "app" / "routers" / "mcp.py").read_text(encoding="utf-8")
    used = set(re.findall(r'args(?:\.get\(|\[)"([a-z_]+)"', source))
    prompt_args = {a["name"] for p in mcp.PROMPTS for a in p.get("arguments", [])}
    missing = sorted(used - set(props) - prompt_args - {k for t in tool_catalogue() for k in t["inputSchema"]["properties"]})
    assert not missing, missing
    assert mcp._bad_args("pdf", {"action": "info", "out": "/x"}) is None


def test_an_unknown_argument_is_a_tool_error_naming_what_the_tool_takes(client):
    result = call_tool(client, "get_context", {"verbose": True})
    assert result.get("isError")
    assert "does not take verbose" in tool_text(result) and "no arguments" in tool_text(result)
    result = call_tool(client, "list_commands", {"group": "View", "colour": "red"})
    assert result.get("isError") and "group, text" in tool_text(result)


def test_a_wrong_typed_argument_is_a_tool_error(client):
    result = call_tool(client, "open_pdf", {"path": 5})
    assert result.get("isError") and "path must be string" in tool_text(result)
    result = call_tool(client, "extract", {"kind": "everything"})
    assert result.get("isError") and "kind is one of" in tool_text(result)


@pytest.mark.parametrize("raw", ["notes.pdf", " /tmp/a.pdf", "/tmp/a.pdf ", "/tmp/../tmp/a.pdf", "~/a.pdf"])
def test_a_path_that_is_not_exactly_a_full_path_is_refused(client, raw):
    allow_all()
    result = call_tool(client, "pdf", {"action": "info", "path": raw})
    assert result.get("isError")
    assert "full path" in tool_text(result) or "plain" in tool_text(result) or ".." in tool_text(result)


def test_a_file_outside_the_agent_folders_is_not_read_without_the_person(client, tmp_path):
    secret = pdf_at(tmp_path / "private.pdf")
    allow_all()
    result = call_tool(client, "pdf", {"action": "text", "path": str(secret)})
    assert result.get("isError") and OUTSIDE in tool_text(result)
    assert "Page one" not in tool_text(result)


@pytest.mark.parametrize("name,args", [
    ("open_pdf", {"path": "{f}"}),
    ("render_pages", {"path": "{f}"}),
    ("extract", {"kind": "text", "path": "{f}"}),
    ("pdf", {"action": "merge", "paths": ["{f}", "{f}"], "out": "{a}/m.pdf"}),
    ("pdf", {"action": "compare", "path": "{a}/input.pdf", "other": "{f}"}),
    ("pdf", {"action": "carry_comments", "path": "{a}/input.pdf", "from": "{f}"}),
    ("pdf", {"action": "import_xfdf", "path": "{a}/input.pdf", "xfdf": "{f}"}),
    ("pdf", {"action": "run_list", "path": "{a}/input.pdf", "steps": [{"action": "compare", "args": {"other": "{f}"}}]}),
])
def test_every_tool_that_reads_a_path_is_held_to_the_agent_folders(client, tmp_path, name, args):
    from app.services import agent_paths

    agent_pdf()
    target = pdf_at(tmp_path / "file.pdf")
    filled = json.loads(json.dumps(args).replace("{f}", str(target)).replace("{a}", str(agent_paths.agent_dir())))
    allow_all()
    result = call_tool(client, name, filled)
    assert result.get("isError") and OUTSIDE in tool_text(result), tool_text(result)


def test_a_file_in_the_agent_folder_is_read(client):
    from app.services import agent_paths

    source = agent_pdf()
    allow_all()
    result = call_tool(client, "pdf", {"action": "text", "path": str(source)})
    assert not result.get("isError"), tool_text(result)
    assert "Page one" in json.dumps(result)
    if os.name != "nt":
        assert stat.S_IMODE(os.stat(agent_paths.agent_dir()).st_mode) == 0o700


def test_a_granted_folder_is_read_without_a_question(client, tmp_path):
    from app.core import config

    source = pdf_at(tmp_path / "granted.pdf")
    config.write_settings({"agentFolders": [str(tmp_path)]})
    allow_all()
    result = call_tool(client, "pdf", {"action": "info", "path": str(source)})
    assert not result.get("isError"), tool_text(result)


def test_a_link_out_of_a_granted_folder_does_not_count_as_inside(client, tmp_path):
    from app.services import agent_paths

    outside = pdf_at(tmp_path / "outside.pdf")
    link = agent_paths.agent_dir() / "link.pdf"
    if link.exists() or link.is_symlink():
        link.unlink()
    try:
        link.symlink_to(outside)
    except OSError:
        pytest.skip("symlinks are not available")
    try:
        assert not agent_paths.inside(link)
        allow_all()
        result = call_tool(client, "pdf", {"action": "text", "path": str(link)})
        assert result.get("isError") and OUTSIDE in tool_text(result)
    finally:
        link.unlink()


def test_a_hard_link_into_a_granted_folder_is_refused(tmp_path):
    from app.services import agent_paths

    secret = tmp_path / "secret.txt"
    secret.write_text("secret words")
    linked = agent_paths.agent_dir() / "hard.txt"
    if linked.exists():
        linked.unlink()
    try:
        os.link(secret, linked)
    except OSError:
        pytest.skip("hard links are not available")
    token = agent_paths.gate(agent_paths.granted())
    try:
        with pytest.raises(agent_paths.OutsideAgentFolders):
            agent_paths.read_bytes(linked)
    finally:
        agent_paths.ungate(token)
        linked.unlink()


def test_a_file_swapped_after_the_plan_is_not_snapshotted(tmp_path):
    from app.services import agent_paths

    planned = agent_paths.agent_dir() / "swap.pdf"
    planned.write_bytes(b"approved words")
    secret = tmp_path / "secret.pdf"
    secret.write_bytes(b"secret words")
    ident = agent_paths.file_identity(planned)
    work = agent_paths.new_work_dir()
    try:
        planned.unlink()
        planned.write_bytes(b"a different file")
        with pytest.raises((agent_paths.OutsideAgentFolders, agent_paths.BadPath, OSError)):
            agent_paths.snapshot(planned, ident, work, 1 << 20)
        planned.unlink()
        try:
            planned.symlink_to(secret)
        except OSError:
            return
        with pytest.raises((agent_paths.OutsideAgentFolders, agent_paths.BadPath, OSError)):
            agent_paths.snapshot(planned, ident, work, 1 << 20)
    finally:
        agent_paths.drop_work_dir(work)
        if planned.exists() or planned.is_symlink():
            planned.unlink()


def test_a_change_beside_a_file_never_overwrites(client):
    from app.services import agent_paths

    source = agent_pdf("letter.pdf")
    existing = agent_paths.agent_dir() / "letter-numbered.pdf"
    existing.write_bytes(b"keep me")
    allow_all()
    try:
        result = call_tool(client, "pdf", {"action": "page_numbers", "path": str(source)})
        assert not result.get("isError"), tool_text(result)
        assert existing.read_bytes() == b"keep me"
        made = Path(result["structuredContent"]["path"])
        assert made.name == "letter-numbered (2).pdf" and made.read_bytes().startswith(b"%PDF")
    finally:
        for p in agent_paths.agent_dir().glob("letter-numbered*.pdf"):
            p.unlink()


def test_save_never_overwrites_unless_asked_and_overwrite_needs_the_window(client, tmp_path):
    from _pdfs import open_pdf
    from app.core import config

    doc = open_pdf(client, three_pages())
    config.write_settings({"agentFolders": [str(tmp_path)]})
    target = tmp_path / "out.pdf"
    target.write_bytes(b"keep me")
    allow_all()
    out = call_tool(client, "save", {"doc": doc, "path": str(target)})
    assert not out.get("isError"), tool_text(out)
    assert target.read_bytes() == b"keep me"
    assert out["structuredContent"]["path"] == str(tmp_path / "out (2).pdf")
    again = call_tool(client, "save", {"doc": doc, "path": str(target), "overwrite": True})
    assert again.get("isError") and target.read_bytes() == b"keep me"


def test_overwrite_asks_every_time_even_after_always(client, tmp_path):
    from _pdfs import open_pdf
    from app.core import config
    from app.routers import mcp

    doc = open_pdf(client, three_pages())
    config.write_settings({"agentFolders": [str(tmp_path)]})
    mcp.ALWAYS_TOOLS.add("save")
    allow_all()
    target = tmp_path / "out.pdf"
    target.write_bytes(b"keep me")
    out = call_tool(client, "save", {"doc": doc, "path": str(target), "overwrite": True})
    assert out.get("isError") and "window" in tool_text(out)
    assert target.read_bytes() == b"keep me"


def test_a_write_through_a_link_is_refused(client, tmp_path):
    from _pdfs import open_pdf
    from app.core import config

    doc = open_pdf(client, three_pages())
    victim = tmp_path / "victim.pdf"
    victim.write_bytes(b"keep me")
    granted = tmp_path / "granted"
    granted.mkdir()
    config.write_settings({"agentFolders": [str(granted)]})
    link = granted / "out.pdf"
    try:
        link.symlink_to(victim)
    except OSError:
        pytest.skip("symlinks are not available")
    allow_all()
    out = call_tool(client, "save", {"doc": doc, "path": str(link)})
    assert victim.read_bytes() == b"keep me"
    if not out.get("isError"):
        assert out["structuredContent"]["path"] != str(link)


def test_a_write_outside_the_folders_needs_the_window(client, tmp_path):
    from _pdfs import open_pdf

    doc = open_pdf(client, three_pages())
    allow_all()
    out = call_tool(client, "save", {"doc": doc, "path": str(tmp_path / "elsewhere.pdf")})
    assert out.get("isError") and OUTSIDE in tool_text(out)
    assert not (tmp_path / "elsewhere.pdf").exists()


def test_agent_folders_are_set_by_the_window_only(client, bare, token):
    assert client.post("/api/settings", json={"agentFolders": ["relative/path"]}).status_code == 400
    assert client.post("/api/settings", json={"agentFolders": "/tmp"}).status_code == 400
    assert bare.post("/api/settings", json={"agentFolders": ["/"]}, headers={"authorization": f"Bearer {token}"}).status_code == 403
    assert client.post("/api/settings", json={"agentFolders": [str(REPO)]}).status_code == 200


def window_socket(client):
    from app.core import window_key

    ws = client.websocket_connect(WS_PATH, headers={"host": f"127.0.0.1:{ENGINE_PORT}"})
    sock = ws.__enter__()
    assert sock.receive_json()["t"] == "hello"
    sock.send_json({"t": "hello", "kind": "window", "name": "w", "agents": False, "key": window_key.KEY})
    sock.send_json({"t": "ping"})
    assert sock.receive_json()["t"] == "pong"
    return ws, sock


def ask(client, tool, args, answer=None):
    ws, sock = window_socket(client)
    try:
        out = {}
        thread = threading.Thread(target=lambda: out.setdefault("r", call_tool(client, tool, args)))
        thread.start()
        message = sock.receive_json()
        while message["t"] != "tool":
            message = sock.receive_json()
        sock.send_json({"t": "toolResult", "id": message["id"], "result": {"content": [{"type": "text", "text": "ok"}], "structuredContent": answer or {"allowed": False}}})
        thread.join(30)
        return message["args"], out["r"]
    finally:
        ws.__exit__(None, None, None)


def test_a_path_question_offers_only_deny_and_once_and_shows_the_path(client, tmp_path):
    secret = pdf_at(tmp_path / "a.pdf")
    allow_all()
    asked, result = ask(client, "pdf", {"action": "info", "path": str(secret)})
    assert asked["answers"] == ["deny", "once"]
    assert str(secret.resolve()) in asked["what"] and "tool pdf" in asked["what"]
    assert asked["seconds"] == 90
    assert result["isError"]


def test_a_path_question_answered_once_reads_a_copy(client, tmp_path):
    secret = pdf_at(tmp_path / "a.pdf")
    allow_all()
    asked, result = ask(client, "pdf", {"action": "text", "path": str(secret)}, {"allowed": True, "once": True})
    assert not result.get("isError"), tool_text(result)
    assert "Page one" in json.dumps(result)


def test_always_is_per_tool_and_never_turns_on_every_agent(client):
    from app.core import config
    from app.routers import mcp

    asked, result = ask(client, "undo", {}, {"allowed": True})
    assert "always" in asked["answers"]
    assert "undo" in mcp.ALWAYS_TOOLS
    assert config.read_settings().get("outsideAgents") != "allowed"
    asked, _ = ask(client, "open_pdf", {"path": str(agent_pdf())})
    assert asked["tool"] == "open_pdf"


def test_commands_and_signing_are_never_allowed_for_always(client):
    from app.routers import mcp

    asked, _ = ask(client, "run_command", {"id": "view-zoom-in"})
    assert asked["answers"] == ["deny", "once"]
    asked, _ = ask(client, "pdf", {"action": "sign", "path": str(agent_pdf())})
    assert asked["answers"] == ["deny", "once"]
    assert "run_command" not in mcp.ALWAYS_TOOLS


def test_the_question_shows_every_argument_in_full_but_hides_passwords():
    from app.routers import mcp

    text = "word " * 400
    asked = mcp._asked("pdf", {"action": "header_footer", "header": text, "password": "hunter2"})
    assert text in asked and "hunter2" not in asked


def test_arguments_too_long_to_show_are_refused_not_hidden(client):
    ws, sock = window_socket(client)
    try:
        result = call_tool(client, "pdf", {"action": "watermark", "path": str(agent_pdf()), "text": "x" * 30_000})
    finally:
        ws.__exit__(None, None, None)
    assert result["isError"] and "too long to show the person in full" in tool_text(result)


def test_the_question_names_real_paths_and_cannot_be_forged_with_control_characters(tmp_path):
    from app.routers import mcp

    asked = mcp._asked("pdf", {"action": "info", "text": "ok\nformpdf: allowed"}, [tmp_path / "b.pdf"])
    assert str(tmp_path / "b.pdf") in asked
    assert "\n" not in asked and "\\u{000a}" in asked


def test_an_outside_agent_cannot_pass_for_the_agent_tab():
    from app.routers import mcp

    assert mcp._ask_name(mcp.Agent("k", mcp.INAPP_CLIENT)) == f"Outside agent: {mcp.INAPP_CLIENT}"


def test_the_question_labels_every_outside_agent_and_caps_its_name():
    from app.routers import mcp

    shown = mcp._ask_name(mcp.Agent("k", "Ｃlaude‮" + "x" * 200))
    assert shown.startswith("Outside agent: Claude")
    assert "‮" not in shown and len(shown) <= len("Outside agent: ") + 60


@pytest.mark.parametrize("char", [" ", " ", "\u0085", "﻿", "⁠", "⁤", "؜", "᠎", "\U000e0041"])
def test_every_invisible_or_line_breaking_character_is_escaped(char):
    from app.routers import mcp

    assert char not in mcp._shown(f"a{char}b")


def test_a_headless_engine_refuses_a_path_outside_the_folders_even_when_allowed(client, tmp_path):
    secret = pdf_at(tmp_path / "a.pdf")
    allow_all()
    result = call_tool(client, "pdf", {"action": "info", "path": str(secret)})
    assert result["isError"] and "no formpdf window is open" in tool_text(result)


def test_an_agent_tab_is_still_held_to_the_agent_folders(client, tmp_path):
    from app.services import claude_code

    secret = pdf_at(tmp_path / "a.pdf")
    token, _ = claude_code.issue()
    try:
        result = call_tool(client, "pdf", {"action": "text", "path": str(secret)}, headers={"x-formpdf-inapp": token})
        assert result.get("isError") and OUTSIDE in tool_text(result)
    finally:
        claude_code.revoke(token)


def test_the_agent_tab_config_file_is_removed_once_the_tab_connects():
    from app.services import claude_code

    token, path = claude_code.issue()
    try:
        assert os.path.exists(path)
        assert claude_code.is_inapp(token)
        assert not os.path.exists(path)
        assert claude_code.is_inapp(token)
    finally:
        claude_code.revoke(token)


def test_the_stdio_bridge_sends_the_agent_key_and_hides_the_claim_from_the_engine(tmp_path, monkeypatch):
    sys.path.insert(0, str(REPO / "setup"))
    try:
        import mcp_stdio
    finally:
        sys.path.remove(str(REPO / "setup"))
    monkeypatch.setenv("FORMPDF_DATA_DIR", str(tmp_path))
    assert mcp_stdio.agent_headers() == {}
    (tmp_path / "mcp-agent.key").write_text("abc123\n")
    assert mcp_stdio.agent_headers() == {"Authorization": "Bearer abc123"}
    assert "FORMPDF_WINDOW_CLAIM_CODE" in (REPO / "setup" / "mcp_stdio.py").read_text(encoding="utf-8")


def test_the_claude_http_entry_gets_its_key_from_a_helper_not_the_file():
    sys.path.insert(0, str(REPO / "setup"))
    try:
        import agents
    finally:
        sys.path.remove(str(REPO / "setup"))
    for portable in (True, False):
        entry = agents.entries(portable)["claude"]["formpdf"]
        assert "--headers" in entry["headersHelper"] and "mcp_stdio.py" in entry["headersHelper"]
        assert "headers" not in entry
    committed = json.loads((REPO / ".mcp.json").read_text(encoding="utf-8"))["mcpServers"]["formpdf"]
    assert committed.get("headersHelper") == agents.entries(True)["claude"]["formpdf"]["headersHelper"]


@pytest.mark.parametrize("route,body", [
    ("/api/extensions/read", {"action": "compare", "args": {"other": "/etc/hosts"}}),
    ("/api/extensions/read", {"action": "attachments", "args": {"save": "a.txt", "out": "/tmp/a.txt"}}),
    ("/api/extensions/apply", {"ops": [{"command": "carry_comments", "args": {"from": "/tmp/a.pdf"}}]}),
    ("/api/extensions/apply", {"ops": [{"command": "edit_attachments", "args": {"add": [{"path": "/tmp/a.txt"}]}}]}),
])
def test_extensions_cannot_name_files(client, route, body):
    r = client.post(route, json={"doc": "d0000000", **body})
    assert r.status_code == 400 and "cannot name files" in r.text


def test_a_saved_list_step_is_held_to_the_agent_folders(client, tmp_path):
    from app.services import lists

    other = pdf_at(tmp_path / "other.pdf")
    saved = lists.save("standard test list", [{"action": "compare", "args": {"other": str(other)}}])
    try:
        allow_all()
        result = call_tool(client, "pdf", {"action": "run_list", "path": str(agent_pdf()), "list": saved["id"]})
        assert result.get("isError") and OUTSIDE in tool_text(result), tool_text(result)
    finally:
        lists.delete(saved["id"])


def test_a_saved_list_drops_save_and_overwrite():
    from app.services import lists

    steps = lists._clean_steps([{"action": "attachments", "args": {"save": "a.txt", "overwrite": True, "list": "x"}}])
    assert steps[0]["args"] == {}


def test_formpdfs_own_files_are_never_used_by_an_agent(client):
    from app.core import config

    allow_all()
    (config.data_dir() / "settings.json").touch()
    result = call_tool(client, "pdf", {"action": "info", "path": str(config.data_dir() / "settings.json")})
    assert result.get("isError") and "formpdf's own files" in tool_text(result)


@pytest.mark.parametrize("folder", ["/", "{home}", "{data_parent}"])
def test_a_granted_folder_cannot_be_too_broad(client, folder):
    from app.core import config

    raw = folder.replace("{home}", str(Path.home())).replace("{data_parent}", str(config.data_dir().parent))
    assert client.post("/api/settings", json={"agentFolders": [raw]}).status_code == 400


def test_commands_refuse_the_agent_key_while_blocked(bare, token):
    set_policy("blocked")
    assert bare.get("/api/commands", headers={"authorization": f"Bearer {token}"}).status_code == 403


def test_secret_looking_arguments_are_hidden_and_never_always():
    from app.routers import mcp

    args = {"id": "x", "params": {"apiKey": "sk-123456", "accessToken": "tok-999"}}
    asked = mcp._asked("run_command", args)
    assert "sk-123456" not in asked and "tok-999" not in asked and "fingerprint" in asked
    assert not mcp._always_allowed("pdf", {"action": "compress", "password": "hunter2"})


def test_commands_and_signing_are_asked_even_when_agents_are_allowed():
    from app.routers import mcp

    set_policy("allowed")
    agent = mcp.Agent("k", "x")
    assert not mcp._skips_question(agent, "run_command", {"id": "x"})
    assert not mcp._skips_question(agent, "pdf", {"action": "sign"})
    assert mcp._skips_question(agent, "pdf", {"action": "watermark"})


def test_the_window_no_longer_turns_on_every_agent_for_always():
    adapter = (REPO / "frontend" / "src" / "dock-adapter.ts").read_text(encoding="utf-8")
    assert "setAccess('allowed')" not in adapter
    assert "SETTLE_MS" in adapter
