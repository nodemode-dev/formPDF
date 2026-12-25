# The shared agent finder

`backend/app/services/agent_lookup.py` is the one finder and starter for the agent programs the formpdf engine runs for the person (Claude Code, Codex, Cursor's agent, Antigravity and Grok). It is shared by the Form family: FormVis is its source, and formpdf holds a byte for byte copy. Nothing in it is specific to formpdf, and it imports only the standard library.

## Current version

| Field | Value |
| --- | --- |
| File | `backend/app/services/agent_lookup.py` |
| Version | 1.2.2 (`VERSION` in the file) |
| SHA-256 | `013a457521ebbaae572ee2716ff5270b0eb183e42c8b12711d1b1ad39d4a0e5f` |

`LOOKUP_HASHES` in `setup/agents.py` records the hash of each version. `./formpdf agents sync` and `./formpdf agents sync --check` fail when the file does not match the hash recorded for the version it states, and `backend/tests/test_agent_manifest.py` checks the same in the engine tests.

## What 1.2.2 adds

- The person's shell is asked for its PATH with a clean environment: a frozen engine's library path is put back as it was, and from an AppImage what points into the bundle is left out.
- `outside_env(base)` gives any program that is not part of the app that same environment, and `shell_env(base)` gives it to a shell tab the person types in, without the variables that only describe the packaging.

## What 1.2.0 does on Windows

- When a program's path and another word both have a space (a home folder such as `C:\Users\Jane Doe`), `start_argv` gives every spaced word that names a file or folder by its short (8.3) name, which has no space, and refuses only when that is not enough (the volume keeps no short names, or the word is not a file or folder).
- `install_argv(kind)` gives the words that run a program's install line in a terminal tab: PowerShell with the line on Windows, the login shell elsewhere. Cursor has a Windows line now, and Grok is the fifth program, with its install lines and its folders (`~/.grok/bin`; on Windows `%USERPROFILE%\.grok\bin` and `%LOCALAPPDATA%\Programs\grok`).
- A `.cmd` or `.bat` program (any letter case, with or without trailing dots or spaces) that is an npm, pnpm or bun shim is started as what it wraps: the runner (`node.exe` or `bun.exe` beside the shim, else `node` or `bun` on PATH) with the script, or the `.exe` the shim names. The words go to it as an argv list, and no command interpreter reads them.
- Any other `.cmd` or `.bat` still goes through `cmd.exe /c`, and only when the command interpreter would pass every word through unchanged. A refused start raises `CommandLineRefused`, an `OSError`; the agent dock answers it with a 400 and the message, which says to pass long or special text through standard input or a file.
- macOS and Linux are unchanged: the program starts through the person's login shell with `exec`.

`backend/tests/test_agent_lookup_windows.py` and `backend/tests/test_agent_start.py` cover this on any system with a made-up environment (`platform="win32"` and shims written into a temporary folder).

## Taking a new version

Copy the file unchanged from FormVis, check its hash and `VERSION` against the FormVis record, add the new line to `LOOKUP_HASHES` (keeping the earlier ones), update this page, and run the engine tests. formpdf never edits the file itself.
