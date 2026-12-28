#!/usr/bin/env python3
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ["formpdf-harness", "formpdf-skillset"]
MANIFEST = ROOT / "agents" / "manifest.json"
APP = "formpdf"
DOCK = {"present": True, "positions": ["bottom", "right"], "tabs": ["antigravity", "chat", "claude", "codex", "cursor", "grok", "ollama", "opencode", "shell"]}
DOCK_DIR = ROOT / "frontend" / "src" / "dock"


def dock_drift() -> list:
    import hashlib

    listed = json.loads((DOCK_DIR / "MANIFEST.json").read_text(encoding="utf-8"))["files"]
    here = {p.name for p in DOCK_DIR.iterdir() if p.is_file() and p.name != "MANIFEST.json"}
    bad = {name for name, digest in listed.items() if not (DOCK_DIR / name).is_file() or hashlib.sha256((DOCK_DIR / name).read_bytes()).hexdigest() != digest}
    return sorted(bad | (here - set(listed)))


def dock_strangers() -> list:
    found = []
    for p in sorted(DOCK_DIR.glob("*.ts")):
        for target in re.findall(r"""(?:from|import)\s*\(?\s*['"]([^'"]+)['"]""", p.read_text(encoding="utf-8")):
            if target.startswith("@xterm/"):
                continue
            if not target.startswith("./") or "/" in target[2:]:
                found.append(f"{p.name} imports {target}")
    return found


LOOKUP = ROOT / "backend" / "app" / "services" / "agent_lookup.py"
LOOKUP_HASHES = {"1.0.0": "252ea9bb9419d4990f174f91914f09800497bc69e98f849f5643bbf4217cc3f3", "1.0.1": "62667f9b68b7d101e1896ce617240424e33b7e498c560bc79d45f0ab26c77d51", "1.0.2": "ca151079ab3a7b0ce1ba270d72cdf7be695b20da3d83bd6f6e4c7ecbbcbb27ea", "1.1.0": "313fcd40541199c920314516026a0b225aeb4915e9a5dc26bf51d1ba05f1da8e", "1.2.0": "83cce4f6826747d70ade7f0340e69602187ca27b8e386e0f913ac06b5bfd911b", "1.2.1": "bce3913411bb91e0d789bd8d118338378564fb5e3944fab4a1110ef35f0a4ea9", "1.2.2": "013a457521ebbaae572ee2716ff5270b0eb183e42c8b12711d1b1ad39d4a0e5f"}


def lookup_problems() -> list:
    import hashlib

    rel = LOOKUP.relative_to(ROOT).as_posix()
    try:
        raw = LOOKUP.read_bytes()
    except OSError:
        return [f"{rel}: missing (the shared finder for the agent programs)"]
    said = re.search(rb'^VERSION = "([^"\r\n]+)"\r?$', raw, re.M)
    version = said.group(1).decode("ascii", "replace") if said else "unknown"
    if LOOKUP_HASHES.get(version) != hashlib.sha256(raw).hexdigest():
        return [f"{rel}: does not match the hash recorded for version {version} (the shared finder changes only as a whole new version)"]
    return []


def lookup():
    import importlib.util

    spec = importlib.util.spec_from_file_location("formpdf_agent_lookup", LOOKUP)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


ENGINE_FACTS = """
import json
from app.main import app
from app.routers import mcp
from app.services import formext_host
tools = [t["name"] for t in mcp.TOOLS]
print(json.dumps({
    "tools": tools,
    "read_only": [t["name"] for t in mcp.TOOLS if t["annotations"]["readOnlyHint"]],
    "approval_gated": [n for n in tools if n in mcp.GATED or n in mcp.GATED_BY_ARGUMENTS],
    "http": "post" in app.openapi().get("paths", {}).get("/mcp", {}),
    "host_api": formext_host.API,
}))
"""
PORT = int(os.environ.get("FORMPDF_PORT") or 8198)
PY = "python" if os.name == "nt" else "python3"
LAUNCH = str(ROOT / ("formpdf.bat" if os.name == "nt" else "formpdf"))
USAGE = """usage: ./formpdf agents install [--dry-run]   set up Claude Code, Codex, Cursor and Grok here and in the folder you ran it from, and Claude Code, Antigravity and Grok for this user
       ./formpdf agents sync [--check]       write agents/manifest.json and the window commands reference from the catalogue, then copy the formpdf skills again
                                             (and mirror .claude/skills to .agents/skills)"""


def home() -> Path:
    return Path(os.environ.get("HOME") or Path.home())


def caller() -> Path:
    raw = os.environ.get("FORMPDF_CALLER_DIR")
    return Path(raw).resolve() if raw else ROOT


def _command_line(parts: list[str]) -> str:
    return subprocess.list2cmdline(parts) if os.name == "nt" else " ".join(shlex.quote(part) for part in parts)


def entries(portable: bool) -> dict:
    script = "${CLAUDE_PROJECT_DIR:-.}/setup/mcp_stdio.py" if portable else str(ROOT / "setup" / "mcp_stdio.py")
    cursor = "${workspaceFolder}/setup/mcp_stdio.py" if portable else str(ROOT / "setup" / "mcp_stdio.py")
    helper = f'{PY} "{script}" --headers' if portable else _command_line([PY, script, "--headers"])
    if portable:
        codex = 'command = "sh"\nargs = ["-c", "exec python3 \\"$(git rev-parse --show-toplevel 2>/dev/null || pwd)/setup/mcp_stdio.py\\""]\n'
    else:
        codex = f"command = {json.dumps(PY)}\nargs = [{json.dumps(str(ROOT / 'setup' / 'mcp_stdio.py'))}]\n"
    return {
        "claude": {"formpdf": {"type": "http", "url": f"http://127.0.0.1:{PORT}/mcp", "headersHelper": helper}, "formpdf-stdio": {"type": "stdio", "command": PY, "args": [script]}},
        "codex": "[mcp_servers.formpdf]\n" + codex + "startup_timeout_sec = 90\ntool_timeout_sec = 3600\n",
        "cursor": {"formpdf": {"command": PY, "args": [cursor]}},
    }


def _backup(path: Path, dry: bool) -> None:
    if path.exists() and not dry:
        shutil.copy2(path, path.with_name(path.name + time.strftime(".bak-%Y%m%d-%H%M%S")))


def _write(path: Path, text: str, dry: bool, said: list) -> None:
    old = path.read_text(encoding="utf-8") if path.exists() else None
    if old == text:
        said.append(f"  {path} already set")
        return
    said.append(f"  {'update' if old is not None else 'write'} {path}")
    if dry:
        return
    _backup(path, dry)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def merge_json(path: Path, servers: dict, dry: bool, said: list) -> None:
    data: dict = {}
    if path.exists() and path.read_text(encoding="utf-8").strip():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            said.append(f"  {path} is not valid JSON; left as it is. Add under mcpServers: {json.dumps(servers)}")
            return
    if not isinstance(data, dict):
        said.append(f"  {path} is not a JSON object; left as it is")
        return
    have = data.get("mcpServers") if isinstance(data.get("mcpServers"), dict) else {}
    data["mcpServers"] = {**have, **servers}
    _write(path, json.dumps(data, indent=2) + "\n", dry, said)


def merge_toml(path: Path, block: str, dry: bool, said: list) -> None:
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    found = re.search(r"(?ms)^\[mcp_servers\.formpdf\]\s*\n.*?(?=^\[|\Z)", text)
    if found:
        new = text[:found.start()] + block + ("\n" if text[found.end():].strip() else "") + text[found.end():]
    else:
        new = (text.rstrip("\n") + "\n\n" if text.strip() else "") + block
    _write(path, new, dry, said)


def configure(folder: Path, portable: bool, dry: bool, said: list) -> None:
    e = entries(portable)
    said.append(f"{folder}:")
    merge_json(folder / ".mcp.json", e["claude"], dry, said)
    merge_toml(folder / ".codex" / "config.toml", e["codex"], dry, said)
    merge_json(folder / ".cursor" / "mcp.json", e["cursor"], dry, said)


def install_claude_user(dry: bool, said: list) -> None:
    said.append("Claude Code (all projects):")
    finder = lookup()
    found = finder.check(finder.find("claude", override_vars=("FORMPDF_CLAUDE_BIN",)))
    if found.state != "runs":
        said.append(f"  {finder.sentence(found, finder.install('claude'))} Once it runs: claude mcp add --scope user formpdf -- {LAUNCH} mcp")
        return
    claude, env = found.path, finder.child_env(found.path)
    try:
        have = finder.run([claude, "mcp", "get", "formpdf"], env, 60)
    except subprocess.SubprocessError:
        said.append(f"  {claude} gave no answer in 60 seconds; run: claude mcp add --scope user formpdf -- {LAUNCH} mcp")
        return
    if have.returncode == 0 and LAUNCH in have.stdout:
        said.append("  MCP server formpdf already set (user scope)")
        return
    said.append(f"  claude mcp add --scope user formpdf -- {LAUNCH} mcp")
    if dry:
        return
    try:
        if have.returncode == 0:
            finder.run([claude, "mcp", "remove", "formpdf", "--scope", "user"], env, 60)
        done = finder.run([claude, "mcp", "add", "--scope", "user", "formpdf", "--", LAUNCH, "mcp"], env, 60)
    except subprocess.SubprocessError:
        said.append("  claude mcp add gave no answer in 60 seconds")
        return
    if done.returncode != 0:
        said.append(f"  claude mcp add failed: {(done.stderr or done.stdout).strip()[:200]}")


def install_antigravity_user(dry: bool, said: list) -> None:
    said.append("Antigravity (all projects):")
    older = home() / ".gemini" / "antigravity-cli" / "mcp_config.json"
    path = home() / ".gemini" / "config" / "mcp_config.json"
    if older.exists() and not path.exists():
        said.append(f"  an older file, {older}, was seen and left alone")
    merge_json(path, {"formpdf": {"command": PY, "args": [str(ROOT / "setup" / "mcp_stdio.py")]}}, dry, said)


def grok_home() -> Path:
    raw = os.environ.get("GROK_HOME", "").strip()
    return Path(raw).expanduser() if raw else home() / ".grok"


def install_grok_user(dry: bool, said: list) -> None:
    said.append("Grok (all projects):")
    block = f"[mcp_servers.formpdf]\ncommand = {json.dumps(PY)}\nargs = [{json.dumps(str(ROOT / 'setup' / 'mcp_stdio.py'))}]\nstartup_timeout_sec = 90\n"
    merge_toml(grok_home() / "config.toml", block, dry, said)


def _files(folder: Path) -> dict:
    return {str(p.relative_to(folder)): p.read_bytes() for p in sorted(folder.rglob("*")) if p.is_file()} if folder.is_dir() else {}


def copy_skill(src: Path, to: Path, dry: bool, said: list) -> bool:
    if to.resolve() == src.resolve():
        return False
    if _files(to) == _files(src):
        said.append(f"  {to} already current")
        return False
    said.append(f"  skill -> {to}")
    if not dry:
        shutil.rmtree(to, ignore_errors=True)
        to.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(src, to)
    return True


def skills(dry: bool, said: list) -> int:
    targets = [home() / ".claude" / "skills", home() / ".agents" / "skills", ROOT / ".agents" / "skills"]
    if caller() != ROOT:
        targets += [caller() / ".claude" / "skills", caller() / ".agents" / "skills"]
    said.append("Skills:")
    changed = 0
    for name in SKILLS:
        src = ROOT / ".claude" / "skills" / name
        if not (src / "SKILL.md").is_file():
            said.append(f"  {name} is not in {src.parent} yet; skipped")
            continue
        for t in targets:
            changed += copy_skill(src, t / name, dry, said)
    return changed


def install(dry: bool) -> int:
    said: list = []
    configure(ROOT, True, dry, said)
    if caller() != ROOT:
        configure(caller(), False, dry, said)
    install_claude_user(dry, said)
    install_antigravity_user(dry, said)
    install_grok_user(dry, said)
    skills(dry, said)
    print(("Would do (dry run):\n" if dry else "") + "\n".join(said))
    if not dry:
        where = caller()
        print(f"""
Next:
  1. Start formpdf: ./formpdf (open the window at the address it prints; the engine at http://127.0.0.1:{PORT}).
  2. Open Claude Code, Codex, Cursor, Antigravity or Grok in {where} and approve the formpdf MCP server
     (Claude Code: /mcp; the formpdf-stdio entry starts the engine itself when it is not running).
     The http entry and the stdio bridge read formpdf's agent key from mcp-agent.key in formpdf's data folder.
  3. Ask: "Use formpdf: add page numbers and a CONFIDENTIAL watermark to ~/Formpdf/Agent/report.pdf". formpdf asks in its window
     before an agent changes anything (deny, once, or always for that tool), and every time it uses a file outside the
     folders agents may use (formpdf's Agent and Exports folders, and any you add) or replaces a file.""")
    return 0


def catalogue_file() -> Path:
    raw = os.environ.get("FORMPDF_DATA_DIR")
    return (Path(raw).expanduser() if raw else home() / "Formpdf") / "commands-catalogue.json"


def _cell(text: object) -> str:
    return " ".join(str(text or "").split()).replace("|", "/")


def _param(name: str, p: dict) -> str:
    kind = p.get("type", "any") + (f" ({' | '.join(map(str, p['enum']))})" if "enum" in p and len(p["enum"]) <= 12 else "")
    bounds = f" {p['min']} to {p['max']}" if "min" in p and "max" in p else f" from {p['min']}" if "min" in p else ""
    return f"`{name}`: {kind}{bounds}{'; required' if p.get('required') else ''}; {_cell(p.get('description'))}"


def commands_reference(rows: list[dict]) -> str:
    """The window's commands as a skill reference, grouped as the catalogue groups them."""
    groups: dict[str, list[dict]] = {}
    for c in sorted(rows, key=lambda c: (str(c.get("group") or "Other"), c["id"])):
        groups.setdefault(c.get("group") or "Other", []).append(c)
    out = ["# formpdf window commands", "",
           f"Generated from the window's command catalogue ({len(rows)} commands) by `./formpdf agents sync`; do not edit by hand. "
           "The live list is the MCP tool `list_commands` (and `describe_command` for one); run one with `run_command`, or from a shell with "
           "`./formpdf cli run [id] key=value`. Changes (marked below) go through the person's consent like every other change.", "",
           "## Contents", ""]
    out += [f"- {g}: {len(v)}" for g, v in groups.items()]
    out.append("")
    for g, items in groups.items():
        out += [f"## {g}", "", "| Id | Name | Does | Use when |", "| --- | --- | --- | --- |"]
        for c in items:
            flags = (f" Changes the {'translation' if g == 'Translate' else 'PDF'}." if c.get("mutates") else "") + (" Asks first." if c.get("risky") else "")
            out.append(f"| `{c['id']}` | {_cell(c.get('label'))} | {_cell(c.get('description'))}{flags} | {_cell(c.get('when'))} |")
        out.append("")
        for c in items:
            if c.get("params"):
                out += [f"### {c['id']} parameters", ""] + [f"- {_param(k, v)}" for k, v in c["params"].items()] + [""]
    return "\n".join(out).rstrip() + "\n"


def generated() -> dict[Path, str]:
    """Skill files written from the running app's data; empty when the window has never published its catalogue."""
    try:
        rows = json.loads(catalogue_file().read_text(encoding="utf-8")).get("commands") or []
    except (OSError, ValueError):
        return {}
    rows = [c for c in rows if isinstance(c, dict) and c.get("id") and not str(c["id"]).startswith(("plugin.", "recent-"))]
    return {ROOT / ".claude" / "skills" / "formpdf-harness" / "references" / "commands.md": commands_reference(rows)} if rows else {}


def engine_python() -> str:
    for py in (ROOT / "backend" / "venv" / "bin" / "python", ROOT / "backend" / "venv" / "Scripts" / "python.exe"):
        if py.is_file():
            return str(py)
    return sys.executable


def engine_facts() -> dict:
    with tempfile.TemporaryDirectory(prefix="formpdf-manifest-") as scratch:
        env = {**os.environ, "FORMPDF_DATA_DIR": scratch, "PYTHONDONTWRITEBYTECODE": "1"}
        done = subprocess.run([engine_python(), "-c", ENGINE_FACTS], cwd=ROOT / "backend", env=env, capture_output=True, text=True)
    if done.returncode != 0:
        raise RuntimeError("cannot read the MCP registry from the engine code (install backend/requirements.txt, then run again): " + (done.stderr.strip().splitlines() or ["no output"])[-1])
    return json.loads(done.stdout.strip().splitlines()[-1])


def skill_entries() -> list[dict]:
    base = ROOT / ".claude" / "skills"
    out = []
    for folder in sorted(p for p in base.iterdir() if (p / "SKILL.md").is_file()) if base.is_dir() else []:
        subs = folder / "sub-skills"
        names = sorted(p.name for p in subs.iterdir() if (p / "SUB-SKILL.md").is_file()) if subs.is_dir() else []
        out.append({"name": folder.name, "sub_skills": names})
    return out


def launch() -> dict:
    import ast

    bins = json.loads((ROOT / "src-tauri" / "tauri.conf.json").read_text(encoding="utf-8"))["bundle"]["externalBin"]
    engine = next((Path(b).name for b in bins if (ROOT / "backend" / f"{Path(b).name.replace('-', '_')}.py").is_file()), None)
    if engine is None:
        raise SystemExit("agents: no program in externalBin has its entry file in backend")
    entry = ast.parse((ROOT / "backend" / f"{engine.replace('-', '_')}.py").read_text(encoding="utf-8"))
    if not any(isinstance(n, ast.Call) and ast.unparse(n.func) == "engine_start.prepare" for n in ast.walk(entry)):
        raise SystemExit(f"agents: {engine} does not take the MCP words")
    start = ast.parse((ROOT / "backend" / "engine_start.py").read_text(encoding="utf-8"))
    words = next(n.value for n in start.body if isinstance(n, ast.Assign) and ast.unparse(n.targets[0]) == "MCP_WORDS")
    return {"binary": engine, "args": ast.literal_eval(words)[0]}


def manifest_text() -> str:
    facts = engine_facts()
    transports = (["stdio"] if (ROOT / "setup" / "mcp_stdio.py").is_file() else []) + (["http"] if facts["http"] else [])
    body = {
        "format": "form-agent-manifest",
        "version": 1,
        "app": APP,
        "mcp": {"tools": facts["tools"], "read_only": facts["read_only"], "approval_gated": facts["approval_gated"], "transports": transports, "launch": launch()},
        "skills": skill_entries(),
        "dock": DOCK,
        "extensions": {"host_api": facts["host_api"]},
    }
    return json.dumps(body, indent=2) + "\n"


def manifest_drift() -> bool:
    return not MANIFEST.is_file() or MANIFEST.read_text(encoding="utf-8") != manifest_text()


def sync(check: bool) -> int:
    said: list = []
    drift = 0
    wanted = manifest_text()
    if not MANIFEST.is_file() or MANIFEST.read_text(encoding="utf-8") != wanted:
        drift += 1
        said.append(f"  {'would write' if check else 'wrote'} {MANIFEST.relative_to(ROOT)}")
        if not check:
            MANIFEST.parent.mkdir(parents=True, exist_ok=True)
            MANIFEST.write_text(wanted, encoding="utf-8")
    made = generated()
    if not made:
        said.append(f"Commands reference: no catalogue at {catalogue_file()} yet; open formpdf once, then sync again")
    for ref, want in made.items():
        if not ref.exists() or ref.read_text(encoding="utf-8") != want:
            drift += 1
            said.append(f"  {'would write' if check else 'wrote'} {ref.relative_to(ROOT)}")
            if not check:
                ref.parent.mkdir(parents=True, exist_ok=True)
                ref.write_text(want, encoding="utf-8")
    broken = [f"  frontend/src/dock/{name} does not match frontend/src/dock/MANIFEST.json; the shared dock folder changes only as a whole new version" for name in dock_drift()]
    broken += [f"  frontend/src/dock/{line}; the shared dock folder imports nothing from formpdf" for line in dock_strangers()]
    broken += [f"  {line}" for line in lookup_problems()]
    said.extend(broken)
    if broken and not check:
        print("\n".join(said))
        print("agents: the shared dock folder or the shared finder is not what its record says; nothing was written for it")
        return 1
    n = skills(check, said) + drift + len(broken)
    print("\n".join(said))
    if check:
        print("agents: in step" if n == 0 else "agents: manifest, skills or references drifted (run ./formpdf agents sync)")
        return 1 if n else 0
    print(f"agents: {n} file{'s' if n != 1 else ''} and skill cop{'ies' if n != 1 else 'y'} updated")
    return 0


def main(argv: list[str]) -> int:
    cmd = argv[0] if argv else "install"
    rest = argv[1:]
    if cmd == "install":
        return install("--dry-run" in rest)
    if cmd == "sync":
        return sync("--check" in rest)
    print(USAGE)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
