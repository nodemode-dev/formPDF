# Architecture

FormPDF is an engine and a window. The engine (Python, FastAPI) holds every PDF as a chain of working copies in the data folder and does all the PDF work. The window (vanilla TypeScript, Vite, pdf.js for display) shows a PDF, collects the person's edits and sends them to the engine, which writes a new version. The MCP server and the headless CLI call the same PDF actions as the window, and their changes land in the open window through a live channel. A Tauri 2 shell hosts both on the desktop; a Kotlin and Chaquopy shell hosts both on Android.

## The parts

| Part | Where | Job |
| --- | --- | --- |
| Engine | `backend/` | the API, versions of every PDF, batch, scan, reviews, AI, connected services, the agent dock's terminals, MCP. See [[Engine]] |
| PDF library | `backend/app/services/pdf/` | every PDF action: edit, redact, annotate, forms, sign, OCR, convert, accessibility, print, PDF/A and PDF/X. See [[PDF-Library]] |
| Window | `frontend/` | Home, the workbench and its tabs, the tools, the menus and the agent dock. See [[Window]] |
| Desktop shell | `src-tauri/` | starts the frozen engine, shows the window, the macOS menu bar, the own titlebar. See [[Desktop-Shell]] |
| Android shell | `android/` | Chaquopy runs the engine in the app; WebView; open, save (ACTION_CREATE_DOCUMENT), share and print bridges; Termux. See [[Android]] |
| MCP and CLI | `backend/app/routers/mcp.py`, `setup/mcp_stdio.py`, `setup/cli.py`, `setup/commands_cli.py` | the MCP server over HTTP and the stdio bridge; `./formpdf run` and `./formpdf cli`. See [[Agents-and-MCP]] |
| Skills | `.claude/skills/` | `formpdf-harness` (doing PDF work) and `formpdf-skillset` (developing FormPDF) |
| Demos | `demo/`, `demos/` | the offline in-browser viewer demo and the sign and protect demo sites |
| Scripts | `setup/`, `formpdf`, `build_app` | install, boot, build, freeze, desktop, Android, notices, translations, agents |

## Top-level folders

| Folder | What lives there |
| --- | --- |
| `backend/` | `backend/app/` (`main.py`, `backend/app/core/`, `backend/app/routers/`, `backend/app/services/`, bundled `backend/app/fonts/` and `backend/app/dict/`), `formpdf_engine.py`, `formpdf_android.py`, `backend/tests/` (pytest), the requirements files |
| `frontend/` | `frontend/src/` and `frontend/tests/` (the Playwright window smoke tests) |
| `src-tauri/`, `android/` | the desktop and Android shells |
| `setup/` | every script the launcher calls |
| `docs/` | `MANUAL.md`, `CONNECT.md`, `EXTENSIONS.md`, `AGENT_LOOKUP.md`, `PARITY.md`, the InDesign script and the sample plug-in |
| `agents/` | `manifest.json`, written by `./formpdf agents sync` |
| `demo/`, `demos/`, `scripts/` | demo sites and their media script |
| `.github/workflows/` | `ci.yml` and `wiki.yml` |

## How an edit flows

Taking Apply redactions as the example:

1. In the Protect tab the person marks matches or areas and presses Apply redactions. The window (`frontend/src/pdf/workbench.ts`, `frontend/src/pdf/api.ts`) posts the boxes to the engine.
2. The engine's PDF router (`backend/app/routers/pdf.py`) never edits in place: it derives a new version of the working copy (`backend/app/services/pdf/docs.py`) and runs the action (`backend/app/services/pdf/redact.py`, `edit.py`).
3. The new version's id comes back; the window loads it, adds a step to its history (Undo and Redo walk the versions), and shows the Edited badge.
4. Save writes the current version to the file the person chooses (in the desktop app a native dialog, in a browser a download, on Android the ACTION_CREATE_DOCUMENT sheet).

An agent's change takes the same route through the `pdf` MCP tool (`backend/app/routers/mcp.py`), after consent, and lands in the open window through the live WebSocket (`backend/app/routers/live.py`, `backend/app/services/bridge.py`), labelled as the agent's.

## Ports, data and keys

In development the window runs on http://localhost:5198 and the engine on 127.0.0.1:8198 (`FORMPDF_PORT`). The data folder is `~/Formpdf` (`FORMPDF_DATA_DIR`), and the engine.json file there tells the stdio bridge where the engine is. The engine binds to loopback; `backend/app/core/local_guard.py` refuses foreign origins, `backend/app/core/window_key.py` ties the window to the engine, and `backend/app/core/agent_key.py` is the key outside agents must send. Keys for AI providers are sealed by `backend/app/core/seal.py`.

## Related

[[Home]] · [[Getting-Started]] · [[Development-Workflow]]
