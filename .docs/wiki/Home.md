# FormPDF

FormPDF is the Form family's PDF editor. It reads, comments, fills, signs, redacts, organizes, converts, checks accessibility and prints PDFs, with an engine on your own computer or device that keeps every PDF as versions, so the window, outside agents (over MCP) and the command line all work on the same documents and nothing leaves the machine. It runs in a browser from source, as a desktop app on macOS, Windows and Linux, and as an Android app.

**Current version:** v0.73.1 · **Stack:** Python and FastAPI engine (pypdf, pypdfium2, pdfplumber, reportlab, pyHanko, RapidOCR), vanilla TypeScript and Vite window with pdf.js, Tauri 2 desktop shell, Kotlin and Chaquopy Android shell · **Platforms:** macOS, Windows, Linux, web (from source), Android (in testing)

## Status at a glance

| Area | State |
| --- | --- |
| The workbench: view, comment, forms, signing, edit, organize, extract, protect, convert, accessibility, print | Stable, covered by the engine's pytest suite and a window smoke test in CI |
| Agents over MCP, the agent dock, `./formpdf run` | Stable on the desktop |
| AI providers and the Assistant (v0.73.0 provider list) | **In testing** |
| NetDocuments and DocuSign | **Not on** until a build carries the services' registrations (`docs/CONNECT.md`) |
| Desktop apps | Released by formcompiler; not run by hand on macOS, Windows or Linux in the last check (`BUILD_NOTES.md`) |
| Android app | **In testing**: in the release, never run on a device or emulator; OCR, Office conversion, terminals and outside agents stay on the desktop |
| Translations | 26 languages; about 101 strings per language still missing (`python3 setup/i18n.py parity`) |

## Where to go

User manual:

- [[User-Manual]] · the overview, the window and common tasks
- [[Manual-Home-and-Files]] · Home, opening, creating, scanning, saving, Batch, Reviews, the data folder
- [[Manual-Workbench-Tabs]] · what each tab does
- [[Manual-Menus]] · every menu item
- [[Manual-Keyboard-Shortcuts]] · every key
- [[Manual-Preferences]] · every page of Preferences, the AI providers and languages
- [[Manual-Agents-and-Assistant]] · the Assistant, the agent dock, outside agents and the command line
- [[Manual-Extensions-and-Plugins]] · action lists, plug-ins and extensions
- [[Manual-Android]] · FormPDF on a tablet or phone

For developers:

- [[Getting-Started]] · install, run from source and build on each system
- [[Architecture]] · how the engine, the window and the shells fit, and how an edit flows
- [[Engine]] · the FastAPI engine, versions, jobs and keys
- [[PDF-Library]] · the PDF actions and their registry
- [[Window]] · the window's code
- [[Agents-and-MCP]] · the MCP server, the stdio bridge, consent and connecting agent programs
- [[Desktop-Shell]] · the Tauri shell
- [[Android]] · how the APK is built, ACTION_CREATE_DOCUMENT and Termux
- [[Development-Workflow]] · conventions and CI
- [[Releasing]] · the release flow and the version sites
- [[Troubleshooting]] · failure modes and fixes

The repository's own manual is `docs/MANUAL.md`; branches and pull requests are in `.docs/BRANCHING.md`.

## Editing this wiki

The source of truth is `.docs/wiki/` in this repository. `.github/workflows/wiki.yml` publishes it to the GitHub wiki on every push to `main` that changes it (and can be started by hand from the Actions tab); it mirrors the folder, so direct edits in the GitHub wiki UI are overwritten. The GitHub wiki must have one page created by hand once before the first publish, or the workflow stops and says so. A change to a subsystem's contract updates its page in the same pull request.

Formatting rule for every page: no emoji and no em dash (U+2014); use the interpunct, a comma, a colon or parentheses. Name real paths, and say what has not been run.
