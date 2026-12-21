# Agents and MCP

FormPDF has an MCP server, an agent dock inside the window, and a headless CLI. All three reach the same engine and the same PDF actions as the window, and an agent's changes land in the open window, labelled as the agent's. The user-facing description is [[Manual-Agents-and-Assistant]]; `docs/MANUAL.md` has the full Agents section and `docs/AGENT_LOOKUP.md` how each agent program is found.

## Layout

| Path | What lives there |
| --- | --- |
| `backend/app/routers/mcp.py` | the MCP server at `/mcp`: tools, the formpdf://guide resource, the `pdf-job` prompt, consent, agent turns, landing changes in the window |
| `setup/mcp_stdio.py` | the stdio bridge (`./formpdf run mcp`; an installed app has `formpdf-engine run mcp`, and `run mcp --check` prints one line with the version and the number of tools): finds the engine through engine.json in the data folder, starts it when it is not running, and sends the agent key |
| `backend/app/core/agent_key.py` | the agent key, a file only the user can read in the data folder; the HTTP address answers 403 without it |
| `backend/app/routers/commands.py`, `backend/app/services/bridge.py` | the window's command catalogue mirrored to the engine, and running a command in the open window |
| `backend/app/routers/agentdock.py`, `backend/app/services/terminal.py`, `claude_code.py`, `agent_programs.py`, `agent_lookup.py`, `chat.py` | the dock's terminals, Claude Code, the other programs, and Chat |
| `setup/agents.py` | `./formpdf agents install` and `sync`: the client entries, the skills, `agents/manifest.json` |
| `setup/cli.py`, `setup/run`, `setup/commands_cli.py` | `./formpdf run` (PDF actions without the window) and `./formpdf cli` (the window's commands) |
| `.claude/skills/` | `formpdf-harness` (doing PDF work) and `formpdf-skillset` (developing FormPDF), mirrored to `.agents/skills` |

## The tools

There are 15 tools over two transports (stdio through the bridge, and HTTP at `/mcp`), as `agents/manifest.json` lists: `get_context`, `get_agent_access`, `open_pdf`, `pdf` (the action registry's actions, about 90), `render_pages`, `extract`, `save`, `undo`, `answer_question`, `list_commands`, `describe_command`, `run_command`, `run_commands`, `extensions_list` and `extension_command`. Six only read and seven wait for the person's Allow.

## Connecting the agent programs

| Program | How it is set up |
| --- | --- |
| Claude Code | `.mcp.json` in the FormPDF folder (written by `agents install`), or `claude mcp add --scope user formpdf -- /path/to/formpdf/formpdf mcp` |
| Codex | `.codex/config.toml`, or `[mcp_servers.formpdf]` with `command` and `args = ["mcp"]` in the user's Codex config |
| Cursor | the project's or the user's mcp.json in a .cursor folder |
| Antigravity | `agents install` adds FormPDF to mcp_config.json in the .gemini config folder |
| Grok Build | reads `.mcp.json`; `agents install` also adds the Codex-style table to config.toml in the .grok folder (or `GROK_HOME`); or `grok mcp add formpdf -- /path/to/formpdf/formpdf mcp` |
| Claude Desktop | `{"mcpServers": {"formpdf": {"command": "/path/to/formpdf/formpdf", "args": ["mcp"]}}}` in claude_desktop_config.json |
| OpenCode | in the dock only; `agents install` writes no OpenCode entry in v0.73.1 |

On Windows the program is `formpdf.bat`. The Agents dialog in the app (Help, Agents and MCP…) shows each entry with a Copy button.

## Consent and Agent access

Reads of the open PDF and of the folders agents may use (`~/Formpdf/Agent`, `~/Formpdf/Exports`, and the agentFolders setting) never ask. A change asks in the window with Deny, Once or Always (for that tool, until restart); window commands, signing, protect, unlock and overwriting ask every time; a file outside those folders gets Deny and Once only, and is refused with no window open. Unanswered questions expire after 90 seconds. Agent access (Ask each time, Allowed, Blocked) can only be changed in the window; if the saved value is changed outside the app it is treated as Ask. The CLI counts as an outside agent.

## The contract

1. A new PDF capability is an action in `backend/app/services/pdf/actions.py`, reached through the `pdf` tool; a new window capability is a command, reached through `run_command`. New top-level tools are rare and never renamed after release.
2. Every changing call is consented before it runs, and lands in the window as an agent turn that Undo agent turn can take back.
3. `./formpdf agents sync` rewrites `agents/manifest.json` and the skill mirrors; `agents sync --check` fails when they drift.
4. The server listens on 127.0.0.1 only; key material never appears in a result.

## On Android

No stdio bridge or outside MCP clients on Android. The dock has Providers and Termux agents; other Form apps signed with the same key can find the engine through the shared engine provider. See [[Android]].

## Related

[[Architecture]] · [[Engine]] · [[Manual-Agents-and-Assistant]]
