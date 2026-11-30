import pytest

from app.services import agent_lookup

NPM_SHIM = """@ECHO off
GOTO start
:find_dp0
SET dp0=%~dp0
EXIT /b
:start
SETLOCAL
CALL :find_dp0

IF EXIST "%dp0%\\node.exe" (
  SET "_prog=%dp0%\\node.exe"
) ELSE (
  SET "_prog=node"
  SET PATHEXT=%PATHEXT:;.JS;=;%
)

endLocal & goto #_undefined_# 2>NUL || title %COMSPEC% & "%_prog%"  "%dp0%\\{target}" %*
"""

ENV = {"COMSPEC": "cmd.exe", "PATH": ""}


def _shim(tmp_path, target, make=True, node=True):
    folder = tmp_path / "npm"
    folder.mkdir(exist_ok=True)
    shim = folder / "claude.cmd"
    shim.write_text(NPM_SHIM.replace("{target}", target), encoding="utf-8")
    if make:
        script = folder.joinpath(*target.split("\\"))
        script.parent.mkdir(parents=True, exist_ok=True)
        script.write_text("", encoding="utf-8")
    if node:
        (folder / "node.exe").write_text("", encoding="utf-8")
    return shim


def test_an_npm_shim_runs_its_script_with_node_and_no_command_interpreter(tmp_path):
    shim = _shim(tmp_path, "node_modules\\@anthropic-ai\\claude-code\\cli.js")
    got = agent_lookup.start_argv([str(shim), "-p", "line one\nline two & 100%"], ENV, "win32")
    folder = shim.parent.resolve()
    assert got == [str(folder / "node.exe"), str(folder / "node_modules" / "@anthropic-ai" / "claude-code" / "cli.js"), "-p", "line one\nline two & 100%"]


@pytest.mark.parametrize("word", ["two\nlines", "tab\there", "nul\x00", "bell\x07", "esc\x1b", "del\x7f", "100%", "%PATH%", 'say "hi"', '"',
                                  "a&b", "a|b", "a>b", "a<b", "a^b", "(a)", "a!b", "a & b", "x | y", "one > two", "(and dialogs)", "wow! yes", "50 %"])
def test_the_command_interpreter_gets_only_words_it_reads_as_text(tmp_path, word):
    bat = tmp_path / "claude.bat"
    with pytest.raises(agent_lookup.CommandLineRefused):
        agent_lookup.start_argv([str(bat), "-p", word], ENV, "win32")


def test_a_refusal_points_to_standard_input_or_a_file(tmp_path):
    bat = tmp_path / "claude.bat"
    with pytest.raises(agent_lookup.CommandLineRefused, match="standard input or a file"):
        agent_lookup.start_argv([str(bat), "--append-system-prompt", "tabs, panels (and dialogs) & more"], ENV, "win32")


def test_plain_words_with_spaces_reach_the_command_interpreter_unchanged(tmp_path):
    bat = tmp_path / "claude.bat"
    got = agent_lookup.start_argv([str(bat), "--append-system-prompt", "tabs, panels and dialogs: more.", ""], ENV, "win32")
    assert got == ["cmd.exe", "/c", str(bat), "--append-system-prompt", "tabs, panels and dialogs: more.", ""]


def test_a_cmd_that_is_not_an_npm_shim_goes_through_the_strict_command_interpreter(tmp_path):
    cmd = tmp_path / "claude.cmd"
    cmd.write_text("@echo off\r\nreal.exe %*\r\n", encoding="utf-8")
    assert agent_lookup.start_argv([str(cmd), "--version"], ENV, "win32") == ["cmd.exe", "/c", str(cmd), "--version"]
    with pytest.raises(agent_lookup.CommandLineRefused):
        agent_lookup.start_argv([str(cmd), "-p", "a (b)"], ENV, "win32")


def test_an_npm_shim_without_node_falls_back_to_the_strict_command_interpreter(tmp_path):
    shim = _shim(tmp_path, "cli.js", node=False)
    (tmp_path / "empty").mkdir()
    env = ENV | {"PATH": str(tmp_path / "empty")}
    assert agent_lookup.start_argv([str(shim), "--version"], env, "win32") == ["cmd.exe", "/c", str(shim), "--version"]
    with pytest.raises(agent_lookup.CommandLineRefused):
        agent_lookup.start_argv([str(shim), "-p", "a & b"], env, "win32")


def test_a_program_that_is_not_a_script_starts_directly_on_windows(tmp_path):
    exe = tmp_path / "claude.exe"
    assert agent_lookup.start_argv([str(exe), "-p", "a&b\n%x%"], ENV, "win32") == [str(exe), "-p", "a&b\n%x%"]


def test_a_refused_start_is_reported_as_a_program_that_does_not_start(tmp_path):
    found = agent_lookup.Found("claude", "Claude Code", path=str(tmp_path / "a&b" / "claude.bat"), state="found")
    agent_lookup.check(found, ENV, 5.0, fresh=True, platform="win32")
    assert found.state == "broken" and "command interpreter" in found.error


def test_the_dock_answers_a_refused_start_with_a_bad_request(tmp_path):
    from fastapi import HTTPException

    from app.routers import agentdock

    def start():
        return agent_lookup.start_argv([str(tmp_path / "claude.bat"), "-p", "a & b"], ENV, "win32")

    with pytest.raises(HTTPException) as caught:
        agentdock._agent(start)
    assert caught.value.status_code == 400 and "standard input or a file" in caught.value.detail
