# The shared agent finder

`backend/app/services/agent_lookup.py` is the one finder and starter for the agent programs the formpdf engine runs for the person (Claude Code, Codex, Cursor's agent and Antigravity). It is shared by the Form family: FormVis is its source, and formpdf holds a byte for byte copy. Nothing in it is specific to formpdf, and it imports only the standard library.

## Current version

| Field | Value |
| --- | --- |
| File | `backend/app/services/agent_lookup.py` |
| Version | 1.1.0 (`VERSION` in the file) |
| SHA-256 | `313fcd40541199c920314516026a0b225aeb4915e9a5dc26bf51d1ba05f1da8e` |

`LOOKUP_HASHES` in `setup/agents.py` records the hash of each version. `./formpdf agents sync` and `./formpdf agents sync --check` fail when the file does not match the hash recorded for the version it states, and `backend/tests/test_agent_manifest.py` checks the same in the engine tests.

## What 1.1.0 does on Windows

- A `.cmd` or `.bat` program (any letter case, with or without trailing dots or spaces) that is an npm, pnpm or bun shim is started as what it wraps: the runner (`node.exe` or `bun.exe` beside the shim, else `node` or `bun` on PATH) with the script, or the `.exe` the shim names. The words go to it as an argv list, and no command interpreter reads them.
- Any other `.cmd` or `.bat` still goes through `cmd.exe /c`, and only when the command interpreter would pass every word through unchanged. A refused start raises `CommandLineRefused`, an `OSError`; the agent dock answers it with a 400 and the message, which says to pass long or special text through standard input or a file.
- macOS and Linux are unchanged: the program starts through the person's login shell with `exec`.

`backend/tests/test_agent_lookup_windows.py` and `backend/tests/test_agent_start.py` cover this on any system with a made-up environment (`platform="win32"` and shims written into a temporary folder).

## Taking a new version

Copy the file unchanged from FormVis, check its hash and `VERSION` against the FormVis record, add the new line to `LOOKUP_HASHES` (keeping the earlier ones), update this page, and run the engine tests. formpdf never edits the file itself.
