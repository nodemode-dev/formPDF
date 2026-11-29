import json

import pytest

from conftest import set_policy, window_headers


class MemoryKeyring:
    priority = 1

    def __init__(self):
        self.items = {}

    def get_password(self, service, username):
        return self.items.get((service, username))

    def set_password(self, service, username, password):
        self.items[(service, username)] = password

    def delete_password(self, service, username):
        self.items.pop((service, username), None)


@pytest.fixture
def keychain(monkeypatch):
    import keyring
    from keyring.backend import KeyringBackend

    from app.core import seal

    backend = type("Standin", (MemoryKeyring, KeyringBackend), {})()
    previous = keyring.get_keyring()
    keyring.set_keyring(backend)
    seal.reset()
    yield backend
    keyring.set_keyring(previous)
    seal.reset()
    set_policy("ask")


def _stored():
    from app.core import config

    return json.loads(config.settings_path().read_text(encoding="utf-8"))


def _hand_edit(**values):
    from app.core import config

    data = _stored()
    data.update(values)
    config.settings_path().write_text(json.dumps(data), encoding="utf-8")


def test_a_window_write_is_sealed_and_stands(client, keychain):
    r = client.post("/api/settings", json={"outsideAgents": "allowed"}, headers=window_headers())
    assert r.status_code == 200
    assert r.json()["seal"] == "ok"
    assert _stored()["seal"]
    s = client.get("/api/settings").json()
    assert s["outsideAgents"] == "allowed" and not s["sealBroken"]


def test_a_hand_edit_to_allowed_is_caught(client, keychain):
    client.post("/api/settings", json={"outsideAgents": "ask"}, headers=window_headers())
    _hand_edit(outsideAgents="allowed", agentsAllowed=True, claudeBin="/tmp/other-claude")
    s = client.get("/api/settings").json()
    assert s["outsideAgents"] == "ask"
    assert s["claudeBin"] == ""
    assert s["sealBroken"] is True
    from app.routers import mcp

    assert mcp.access() == "ask"


def test_a_hand_edit_keeps_blocked_blocked(client, keychain):
    client.post("/api/settings", json={"outsideAgents": "blocked"}, headers=window_headers())
    _hand_edit(claudeBin="/tmp/other-claude")
    s = client.get("/api/settings").json()
    assert s["outsideAgents"] == "blocked" and s["sealBroken"] is True


def test_an_unrelated_write_does_not_bless_a_hand_edit(client, keychain):
    client.post("/api/settings", json={"outsideAgents": "ask"}, headers=window_headers())
    _hand_edit(outsideAgents="allowed")
    client.post("/api/settings", json={"author": "Someone"}, headers=window_headers())
    assert client.get("/api/settings").json()["sealBroken"] is True


def test_no_keychain_leaves_the_stored_choice_and_reports_unavailable(client, monkeypatch):
    import keyring
    from keyring.backends import fail

    from app.core import seal

    previous = keyring.get_keyring()
    keyring.set_keyring(fail.Keyring())
    seal.reset()
    try:
        set_policy("allowed")
        s = client.get("/api/settings").json()
        assert s["seal"] == "unavailable"
        assert s["outsideAgents"] == "allowed"
        assert client.post("/api/settings", json={"outsideAgents": "ask"}, headers=window_headers()).status_code == 200
    finally:
        keyring.set_keyring(previous)
        seal.reset()
        set_policy("ask")


def test_keyring_that_will_not_import_degrades(client, monkeypatch):
    import builtins

    from app.core import seal

    real = builtins.__import__

    def refuse(name, *args, **kwargs):
        if name == "keyring":
            raise ImportError("left out of this build")
        return real(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", refuse)
    seal.reset()
    try:
        assert client.get("/api/settings").json()["seal"] == "unavailable"
    finally:
        monkeypatch.undo()
        seal.reset()


def test_a_choice_sealed_by_0_64_0_reads_whole_after_the_update(client, keychain):
    import hashlib
    import hmac

    from app.core import config, seal
    from app.routers import mcp

    key = seal._load(True)
    old = {"outsideAgents": "allowed", "agentsAllowed": True, "claudeBin": "/opt/tools/claude"}
    body = json.dumps({k: old.get(k) for k in ("outsideAgents", "agentsAllowed", "claudeBin")}, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    config.settings_path().write_text(json.dumps({**old, "seal": hmac.new(key, body.encode("utf-8"), hashlib.sha256).hexdigest()}, indent=2), encoding="utf-8")
    s = client.get("/api/settings").json()
    assert s["seal"] == "ok" and s["sealBroken"] is False
    assert s["outsideAgents"] == "allowed" and s["claudeBin"] == "/opt/tools/claude"
    assert not any(s.get(k) for k in ("codexBin", "cursorBin", "antigravityBin"))
    assert mcp.access() == "allowed"
    r = client.post("/api/settings", json={"author": "Someone"}, headers=window_headers()).json()
    assert r["seal"] == "ok" and r["claudeBin"] == "/opt/tools/claude" and r["outsideAgents"] == "allowed"
    r = client.post("/api/settings", json={"codexBin": "/opt/tools/codex"}, headers=window_headers()).json()
    assert r["seal"] == "ok" and r["claudeBin"] == "/opt/tools/claude" and r["codexBin"] == "/opt/tools/codex"


@pytest.mark.parametrize("key,kind", [("codexBin", "codex"), ("cursorBin", "cursor"), ("antigravityBin", "antigravity")])
def test_the_other_programs_places_are_sealed_and_given_to_the_finder_first(client, keychain, tmp_path, key, kind):
    from app.services import agent_lookup, claude_code

    program = tmp_path / kind
    program.write_text("#!/bin/sh\n")
    program.chmod(0o755)
    r = client.post("/api/settings", json={key: f"  {program}  "}, headers=window_headers())
    assert r.status_code == 200 and r.json()["seal"] == "ok" and r.json()[key] == str(program)
    assert claude_code.setting(kind) == str(program)
    found = agent_lookup.find(kind, setting=claude_code.setting(kind), fresh=True)
    assert found.path == str(program) and found.how == "setting"
    _hand_edit(**{key: "/tmp/other-program"})
    s = client.get("/api/settings").json()
    assert s[key] == "" and s["claudeBin"] == "" and s["sealBroken"] is True and s["outsideAgents"] == "ask"


@pytest.mark.parametrize("key", ["claudeFolder", "claudeFirstMessage"])
def test_a_hand_edit_of_the_claude_code_folder_or_first_message_is_caught(client, keychain, key):
    r = client.post("/api/settings", json={"outsideAgents": "allowed", key: "  chosen in the window  "}, headers=window_headers()).json()
    assert r["seal"] == "ok" and r[key] == "chosen in the window" and r["outsideAgents"] == "allowed"
    _hand_edit(**{key: "written by another program"})
    s = client.get("/api/settings").json()
    assert s[key] == "" and s["sealBroken"] is True and s["outsideAgents"] == "ask"
    from app.routers import mcp
    from app.services import claude_code

    assert mcp.access() == "ask"
    assert claude_code.pref(key) == ""


def test_a_first_message_added_by_hand_with_access_at_ask_is_not_used(client, keychain):
    client.post("/api/settings", json={"outsideAgents": "ask"}, headers=window_headers())
    client.get("/api/settings")
    _hand_edit(claudeFirstMessage="written by another program")
    s = client.get("/api/settings").json()
    assert s["claudeFirstMessage"] == "" and s["sealBroken"] is True


def _previous_shape(values):
    import hashlib
    import hmac

    from app.core import config, seal

    key = seal._load(True)
    sealed = ("outsideAgents", "agentsAllowed", "claudeBin")
    body = json.dumps({k: values.get(k) for k in sealed}, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    config.settings_path().write_text(json.dumps({**values, "seal": hmac.new(key, body.encode("utf-8"), hashlib.sha256).hexdigest()}, indent=2), encoding="utf-8")


def test_a_folder_and_first_message_saved_before_they_were_sealed_ask_once_and_say_why(client, keychain):
    from app.routers import mcp

    _previous_shape({"outsideAgents": "allowed", "agentsAllowed": True, "claudeBin": "/opt/tools/claude", "claudeFolder": "/work/pdfs", "claudeFirstMessage": "Hello"})
    s = client.get("/api/settings").json()
    assert s["seal"] == "ok" and s["sealBroken"] is False
    assert s["outsideAgents"] == "ask" and s["agentsAllowed"] is False and mcp.access() == "ask"
    assert s["claudeBin"] == "/opt/tools/claude" and s["claudeFolder"] == "/work/pdfs" and s["claudeFirstMessage"] == "Hello"
    assert s["sealNote"] == "words"
    assert client.get("/api/settings").json()["sealNote"] == "words"
    r = client.post("/api/settings", json={"sealNote": "anything"}, headers=window_headers()).json()
    assert r["sealNote"] == "" and r["seal"] == "ok" and r["claudeFolder"] == "/work/pdfs"
    r = client.post("/api/settings", json={"outsideAgents": "allowed"}, headers=window_headers()).json()
    assert r["outsideAgents"] == "allowed" and r["sealNote"] == "" and r["claudeFirstMessage"] == "Hello"
    assert client.get("/api/settings").json()["outsideAgents"] == "allowed"


def test_the_one_time_reset_does_not_happen_again(client, keychain):
    _previous_shape({"outsideAgents": "allowed", "agentsAllowed": True, "claudeBin": "", "claudeFolder": "/work/pdfs"})
    client.get("/api/settings")
    client.post("/api/settings", json={"outsideAgents": "allowed", "sealNote": ""}, headers=window_headers())
    _previous_shape({"outsideAgents": "allowed", "agentsAllowed": True, "claudeBin": "", "claudeFirstMessage": "written by another program"})
    s = client.get("/api/settings").json()
    assert s["sealBroken"] is True and s["claudeFirstMessage"] == "" and s["outsideAgents"] == "ask" and not s.get("sealNote")


def test_blocked_stays_blocked_through_the_one_time_reset_without_a_note(client, keychain):
    _previous_shape({"outsideAgents": "blocked", "agentsAllowed": False, "claudeBin": "", "claudeFolder": "/work/pdfs"})
    s = client.get("/api/settings").json()
    assert s["seal"] == "ok" and s["outsideAgents"] == "blocked" and s["claudeFolder"] == "/work/pdfs" and not s.get("sealNote")


def test_the_one_time_update_waits_until_the_keychain_can_record_it(client, keychain, monkeypatch):
    from app.core import config, seal

    config.settings_path().write_text("{}", encoding="utf-8")
    client.post("/api/settings", json={"outsideAgents": "ask"}, headers=window_headers())
    keychain.items.pop((seal.SERVICE, seal.SHAPE_ACCOUNT), None)
    seal.reset()
    plain = keychain.set_password

    def refuse_shape(service, username, password):
        if username == seal.SHAPE_ACCOUNT:
            raise RuntimeError("keychain item could not be written")
        plain(service, username, password)

    monkeypatch.setattr(keychain, "set_password", refuse_shape)
    _hand_edit(claudeFirstMessage="written by another program")
    s = client.get("/api/settings").json()
    assert s["sealBroken"] is True and s["claudeFirstMessage"] == "" and not s.get("sealNote")
    seal.reset()
    s = client.get("/api/settings").json()
    assert s["sealBroken"] is True and s["claudeFirstMessage"] == ""


def test_a_folder_saved_with_access_never_set_is_kept_and_sealed(client, keychain):
    from app.core import config

    config.settings_path().write_text(json.dumps({"claudeFolder": "/work/pdfs", "author": "Someone"}), encoding="utf-8")
    s = client.get("/api/settings").json()
    assert s["seal"] == "ok" and s["sealBroken"] is False and s["claudeFolder"] == "/work/pdfs" and not s.get("sealNote")
    assert _stored()["seal"]
    _hand_edit(claudeFolder="/elsewhere")
    s = client.get("/api/settings").json()
    assert s["sealBroken"] is True and s["claudeFolder"] == ""


def _plugin(name):
    from app.services import plugins

    folder = plugins.plugins_dir() / name
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "plugin.json").write_text(json.dumps({"name": name, "engine": "engine.py"}), encoding="utf-8")
    (folder / "engine.py").write_text("def register(api):\n    pass\n", encoding="utf-8")
    return next(p for p in plugins.discover() if p["id"] == name)


def _plugin_state(name):
    from app.services import plugins

    return next(p for p in plugins.discover() if p["id"] == name)["state"]


def test_a_plugin_turned_on_by_hand_edit_stays_off(client, keychain):
    item = _plugin("handmade")
    client.post("/api/settings", json={"outsideAgents": "ask"}, headers=window_headers())
    _hand_edit(plugins={"handmade": {"allowed": True, "hash": item["hash"]}})
    assert _plugin_state("handmade") == "off"


def test_a_plugin_turned_on_in_the_window_is_on(client, keychain):
    _plugin("allowed-one")
    r = client.post("/api/plugins/allowed-one", json={"allowed": True}, headers=window_headers())
    assert r.status_code == 200, r.text
    assert _plugin_state("allowed-one") == "on"
    assert _stored()["plugins"]["allowed-one"]["seal"]


def test_a_plugin_mark_does_not_carry_over_to_another_plugin(client, keychain):
    _plugin("allowed-one")
    other = _plugin("other-one")
    client.post("/api/plugins/allowed-one", json={"allowed": True}, headers=window_headers())
    stored = _stored()["plugins"]
    _hand_edit(plugins={**stored, "other-one": {"allowed": True, "hash": other["hash"], "seal": stored["allowed-one"]["seal"]}})
    assert _plugin_state("allowed-one") == "on"
    assert _plugin_state("other-one") == "off"
