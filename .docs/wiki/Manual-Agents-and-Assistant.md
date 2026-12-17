# Agents and the Assistant

FormPDF can be worked by AI in three ways: the **Assistant** tab, which asks a language model about the open PDF; the **agent dock**, which runs agent programs beside the PDF; and **outside agents** (Claude Code, Codex, Cursor, Antigravity, Grok Build and Claude Desktop) that reach FormPDF's MCP server. OpenCode runs in the dock; `./formpdf agents install` writes no OpenCode entry in v0.73.1. They see the PDF you have open, and their changes land in the window live. The section "Agents" of `docs/MANUAL.md` has more.

## The Assistant tab

It uses the provider chosen in Preferences, AI (off until you choose one; see [[Manual-Preferences]]).

- **Ask this PDF**: type a question and Ask (Mod+Enter), or Summarise at a length. The answer cites the pages it comes from as page buttons; quotations FormPDF could not find on the cited page are underlined so you know to check them.
- **Generate a presentation**: an outline from this PDF and any files you add by path, which you edit before Create presentation saves it as PowerPoint.
- **Generate a picture**: placed on the current page as a picture you can move, resize and crop (needs OpenAI or a picture server on your computer).

## The agent dock

Window, Show agent dock and terminal (Mod+J) opens it. On the desktop it has:

| Tab | What it is |
| --- | --- |
| Chat | Chat with Claude about this PDF (Alt+Mod+J) |
| Terminal | New terminal: a shell |
| Claude Code, Codex, OpenCode, Grok Build, Cursor, Antigravity | each program in a tab, with FormPDF's tools attached. Claude Code in the dock is Shift+Mod+J |
| Ollama | a model on this computer |
| Providers | chooses the provider the AI tools use, and opens the Assistant |

Programs not on the computer are listed under Not found with their install line and an Install button (also Window, Install Claude Code and the rest), which runs the maker's own installer where you can see it. Sign in to a program once as it says; FormPDF never signs in for you.

On Android the dock has two tabs, **Providers** and **Termux agents**; see [[Manual-Android]].

## Outside agents

Start FormPDF first (`./formpdf`), then set the agents up:

- **All at once:** `./formpdf agents install` writes the project files for Claude Code and Grok Build (`.mcp.json`), Codex (`.codex/config.toml`) and Cursor (mcp.json in the .cursor folder) in the FormPDF folder and the folder you ran it from, adds FormPDF to Antigravity's mcp_config.json in the .gemini config folder and to Grok Build's config.toml in the .grok folder, and installs the skills. `--dry-run` shows what it would do.
- **One program:** Help, Agents and MCP… shows each program's entry with Copy buttons, the MCP address, the engine's port and data folder, and Copy a starter prompt.
- **Claude Desktop:** add `{"mcpServers": {"formpdf": {"command": "/path/to/formpdf/formpdf", "args": ["mcp"]}}}` to claude_desktop_config.json.

Each entry runs FormPDF's stdio bridge (`./formpdf mcp`), which sends the agent key from the data folder; the HTTP address alone answers 403 without it.

## Agent access and the questions

Agents read the open PDF and the files in the folders agents may use (`~/Formpdf/Agent`, `~/Formpdf/Exports`, and any folder in the agentFolders setting) without asking. When an agent tries to change a PDF or write a file, FormPDF asks in its window and shows the tool and everything it was given: **Deny**, **Once**, or **Always** for that tool until FormPDF restarts. Window commands, signing, protect, unlock and replacing a file ask every time. Unanswered questions expire after 90 seconds. Agent access (Ask each time, Allowed, Blocked) is in Preferences, Plugins, Outside Agents and in the Agents dialog; only the window can change it.

**Undo agent turn** (Alt+Mod+Z), or **Undo turn** next to the agent's last change in the status bar, takes back the agent's whole last turn. Nothing an agent does is written to disk until you or the agent saves.

## The command line

`./formpdf run <action> <file>` does one PDF action without the window, through the same code the agents use, and writes `[name]-[action].pdf` beside the input. It counts as an outside agent: reading actions always work (unless access is Blocked), but a change is refused while access is Ask, because there is no window to ask in. `./formpdf run actions` lists every action; `./formpdf cli list` lists the window's own commands.

Related: [[Agents-and-MCP]] · [[User-Manual]]
