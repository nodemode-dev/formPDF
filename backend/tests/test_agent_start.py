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


def test_a_shim_naming_a_script_outside_its_folder_is_not_followed(tmp_path):
    (tmp_path / "elsewhere.js").write_text("", encoding="utf-8")
    shim = _shim(tmp_path, "..\\elsewhere.js", make=False)
    assert agent_lookup.start_argv([str(shim), "--version"], ENV, "win32") == ["cmd.exe", "/c", str(shim), "--version"]


@pytest.mark.parametrize("word", ["two\nlines", "tab\there", "nul\x00", "bell\x07", "del\x7f", "100%", "%PATH%", 'say "hi"', "a&b", "a|b", "a>b", "a<b", "a^b", "(a)", "a!b"])
def test_the_command_interpreter_gets_only_words_it_reads_as_text(tmp_path, word):
    bat = tmp_path / "claude.bat"
    with pytest.raises(agent_lookup.Refused):
        agent_lookup.start_argv([str(bat), "-p", word], ENV, "win32")


def test_special_characters_inside_a_quoted_word_reach_the_program(tmp_path):
    bat = tmp_path / "claude.bat"
    got = agent_lookup.start_argv([str(bat), "--append-system-prompt", "tabs, panels (and dialogs) & more", ""], ENV, "win32")
    assert got == ["cmd.exe", "/c", str(bat), "--append-system-prompt", "tabs, panels (and dialogs) & more", ""]


def test_a_program_that_is_not_a_script_starts_directly_on_windows(tmp_path):
    exe = tmp_path / "claude.exe"
    assert agent_lookup.start_argv([str(exe), "-p", "a&b\n%x%"], ENV, "win32") == [str(exe), "-p", "a&b\n%x%"]


def test_a_refused_start_is_reported_as_a_program_that_does_not_start(tmp_path):
    found = agent_lookup.Found("claude", "Claude Code", path=str(tmp_path / "a&b" / "claude.bat"), state="found")
    agent_lookup.check(found, ENV, 5.0, fresh=True, platform="win32")
    assert found.state == "broken" and "command interpreter" in found.error
