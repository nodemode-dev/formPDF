# Engine

The engine is FormPDF's Python program: a FastAPI app on 127.0.0.1 that keeps every PDF as versions in the data folder and serves the window, the agent dock, the MCP server and the batch and scan jobs. It is the same code on the desktop (frozen with PyInstaller, started by the Tauri shell), in a browser setup (`./formpdf serve`) and on Android (run by Chaquopy inside the app). The PDF work itself lives in the PDF library, see [[PDF-Library]].

## Layout

| Path | What lives there |
| --- | --- |
| `backend/formpdf_engine.py` | the desktop entry and `--selfcheck` |
| `backend/formpdf_android.py` | the Android entry: the data folder in the app's storage, a free port, uvicorn in a thread |
| `backend/app/main.py` | the app, its guards and every router |
| `backend/app/core/` | `config.py`, `runtime.py`, `startup.py`, `ids.py`, `local_guard.py` (loopback and origin), `window_key.py`, `agent_key.py` (the key outside agents send), `seal.py` (sealed keys) |
| `backend/app/routers/pdf.py` | open, open by path, recent, every PDF action as a new version, save, render |
| `backend/app/routers/batch.py`, `lists.py`, `reviews.py`, `scan.py` | Batch, action lists, Reviews, scanners |
| `backend/app/routers/ai.py`, `identity.py`, `connect.py` | the AI providers and the Assistant, digital IDs, connected services (NetDocuments, DocuSign) |
| `backend/app/routers/live.py`, `commands.py`, `extensions.py` | the window's live WebSocket, the window's command catalogue, extensions |
| `backend/app/routers/agentdock.py`, `mcp.py` | the dock's terminals, Claude Code and Chat; the MCP server |
| `backend/app/services/` | `providers.py` and `ai.py` (the providers and their calls), `terminal.py`, `claude_code.py`, `agent_programs.py`, `agent_lookup.py`, `chat.py`, `bridge.py` (window calls), `events.py`, `lists.py`, `plugins.py`, `scan.py`, `office.py` (LibreOffice), `connect.py`, `docusign.py`, `netdocs.py`, `formext_host.py`, `formportal_paths.py`, `session.py`, `media.py` |
| `backend/app/fonts/`, `backend/app/dict/` | the bundled fonts and the English dictionary |
| `backend/tests/` | the pytest suite (guards, consent, MCP, versions, redaction, sanitize, signatures, forms, pages, notices and more) |

## How it works

Every opened or created PDF gets an id and a file in the data folder's Pdf folder. A changing action never edits that file: `_derive` in `backend/app/routers/pdf.py` runs the action on a copy and records the new version with its parent, re-applying the password of a protected PDF. The window's Undo and Redo walk those versions; Save writes one of them out.

Long work (Batch, OCR, scanning) runs as jobs with progress. The window and the dock listen on server-sent events (`/api/events`) and the live WebSocket (`/api/live`), which also carries agents' changes into the open window.

AI calls go through `backend/app/services/providers.py`: the preset providers and your own OpenAI-compatible ones, their models and keys. Keys are in the system keychain, or in a file sealed by `backend/app/core/seal.py` (with the Android Keystore's key on Android).

## The contract

1. A changing action always derives a new version; nothing is edited in place, so Undo and agent turns can always go back.
2. A new PDF action is registered once in the action registry (`backend/app/services/pdf/actions.py`), so the window, Batch, action lists, the MCP `pdf` tool and `./formpdf run` all get it.
3. The engine binds to 127.0.0.1 only and refuses foreign origins; outside agents need the agent key, and only the window can change Agent access.
4. Nothing reaches the network unless the person set it up (an AI provider, a timestamp server, a connected service); Preferences, General, Network lists every connection.
5. A form's own JavaScript is never run; Office files are converted with macros off and linked content not updated.
6. Source files carry no comments; the reasoning is in `backend/HASHOUT_LOG.md`.

## Gotchas

- One engine per data folder; engine.json in the data folder names the running one and is removed when it stops.
- OCR needs `backend/requirements_ocr.txt` (left out with `FORMPDF_NO_OCR=1`), and is not on Android.
- Office conversion needs LibreOffice installed separately, and is not on Android.

## Related

[[Architecture]] · [[PDF-Library]] · [[Agents-and-MCP]]
