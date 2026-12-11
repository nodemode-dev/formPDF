import re

import pytest

READS = {"GET", "HEAD", "OPTIONS"}
OPEN = {("POST", "/api/window/key")}


def write_operations(app):
    return [(m.upper(), path) for path, item in app.openapi()["paths"].items() for m in item if m.upper() not in READS]


def test_the_open_list_is_short_and_named():
    from app.core import window_key

    assert set(window_key.OPEN) == {"/api/window/key", "/api/health", "/api/version"}


def test_every_write_route_needs_the_window_key(app, bare):
    ops = write_operations(app)
    assert len(ops) > 40
    answered = []
    for method, path in ops:
        if (method, path) in OPEN or path.startswith("/mcp"):
            continue
        url = re.sub(r"\{[^}]+\}", "x", path)
        for headers in ({}, {"x-formpdf-window-key": "x" * 43}):
            r = bare.request(method, url, json={}, headers=headers)
            if r.status_code != 403 or r.json() != {"detail": "Only the formpdf window can do this"}:
                answered.append(f"{method} {path} {r.status_code}")
    assert not answered, "write routes that answer without the window key (add the key, or name the route in window_key.OPEN with its caller): " + ", ".join(answered)


@pytest.mark.parametrize("path", ["/api/ai/test", "/api/ai/ask", "/api/pdf/open-path", "/api/batch/run"])
def test_named_write_routes_refuse_without_the_key(bare, path):
    assert bare.post(path, json={}).status_code == 403


def test_the_mcp_path_needs_the_agent_key(bare):
    from app.core import agent_key, config

    ping = {"jsonrpc": "2.0", "id": 1, "method": "ping", "params": {}}
    headers = {"mcp-protocol-version": "2025-11-25"}
    assert bare.post("/mcp", json=ping, headers=headers).status_code == 403
    agent_key.ensure(config.data_dir())
    token = agent_key.read(config.data_dir())
    assert bare.post("/mcp", json=ping, headers={**headers, "authorization": f"Bearer {token}"}).status_code == 200
