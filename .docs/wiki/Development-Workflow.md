# Development workflow

How changes are made to FormPDF: the conventions every change follows, the checks CI runs, and where the branch model lives. The branch model is in `.docs/BRANCHING.md`; the release is on [[Releasing]]. `CLAUDE.md` and `AGENTS.md` hold the same rules for coding agents, and the `formpdf-skillset` skill routes a change.

## Conventions

| Rule | What it means here |
| --- | --- |
| Surgical edits | an existing file is changed by hand, one region at a time; no scripted edits |
| No comments in code | near-zero comments; the reasoning goes in `frontend/HASHOUT_LOG.md`, `backend/HASHOUT_LOG.md` and `android/HASHOUT_LOG.md` (and the demos' own logs) |
| Versions with dots | `v0.73.1`, the same on every version site |
| Commits | nodemode-ai's own work has one author and committer, `nodemode-ai <mackin@nodemode.ai>`. A contributor, and any chat or agent working for one, commits under the contributor's own name and GitHub email; nobody re-authors, re-signs, squashes or rebases another person's commits. No co-author, session or "Generated with" line; Conventional Commits `type(scope): summary (x.y.z)` with a body, the version bump commit last |
| Pull requests | merged into `main` with a merge commit through the owner's `fpush`; never squashed |
| Commands | every window action is a command (group, description, when, params, mutates, risky), mirrored to `/api/commands`, so agents and the CLI get it too |
| Translations | a changed English string is changed in every table in `frontend/src/ui/i18n/`; `python3 setup/i18n.py parity` must not get worse |
| Zero flash | patch nodes, never rebuild a live container; tokens for colour and every `z-index`; icons are inline `currentColor` SVG |
| Licences | permissive only: no PyMuPDF, pdf2docx or ghostscript; every new dependency, font or data file gets a row in `NOTICE.md`; `python setup/notices.py --check` checks what ships |
| Names | other vendors' product names only to describe a format or compatibility, never as a tab, command or tool name |
| Redaction | the find-and-redact rules recorded in `CLAUDE.md` are binding: a mark looks exactly as it will once applied |
| Characters | no emoji in any tracked text and no em dash in tracked markdown; CI checks both |

## What CI runs

`.github/workflows/ci.yml` runs on pull requests and on pushes to `main` and `compile_v*`. A pull request's newer push cancels its older run; runs on main and compile branches are never cancelled, because formcompiler releases a commit only when this workflow passed on it.

| Job | Checks |
| --- | --- |
| `frontend` | `npm ci`, `npm audit`, `npm run build` |
| `backend` | the requirements, `python -m compileall`, `formpdf_engine.py --selfcheck`, then the engine is booted and probed |
| `test` | the pytest suite in `backend/tests`, and `setup/notices.py --check` |
| `android-engine` | the Android package set on Linux at the same versions, the selfcheck, the Android entry and the engine suite |
| `window` | the window built, then the Playwright smoke test in `frontend/tests/window` |
| `scripts` | `bash -n` on every shell script, and no em dash in tracked markdown and no emoji in tracked text |

CI does not build the desktop packages or the APK; formcompiler does that at release time.

## Before opening a pull request

```sh
./formpdf doctor
(cd frontend && npm run build)
(cd backend && python -m pytest tests -q)
python3 setup/i18n.py parity
python setup/notices.py --check
```

## Tests

Tests live in `backend/tests/` and `frontend/tests/` and run in CI. Write only the tests the family test plan names; the existing suites cover the guards, consent, MCP, versions, redaction, sanitising, signatures, forms, pages, notices and the window key.

## The wiki

`.docs/wiki/` is the source of the GitHub wiki, published by `.github/workflows/wiki.yml` (see [[Home]]). A change to a subsystem's contract updates its page in the same pull request.

## Related

[[Getting-Started]] · [[Architecture]] · [[Releasing]] · [[Troubleshooting]]
