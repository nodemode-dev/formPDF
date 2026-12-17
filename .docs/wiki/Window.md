# Window

The window is FormPDF's interface: vanilla TypeScript built by Vite, with pdf.js for showing pages. It has two faces, Home and the workbench, and keeps a history of the open PDF's versions. Every action is a command with a label, keys and search words, so the menus, the Mod+K search, the agent catalogue and `./formpdf cli` see the same list.

## Layout

| Path | What lives there |
| --- | --- |
| `frontend/src/main.ts`, `frontend/src/app.ts` | the entry; the app's commands (Home, the dock, the Install commands, the demos), dialogs, dropping files |
| `frontend/src/ui/` | `home.ts`, `menu.ts` (the menu bar and pop-up menus), `native-menu.ts` (the macOS menu bar), `caption-buttons.ts` (the own titlebar), `palette.ts` (Mod+K), `commands.ts`, `app-dialogs.ts` (Preferences, Agents, Help), `batch.ts`, `reviews.ts`, `resume.ts`, `themes.ts`, `ui-scale.ts`, `platform.ts`, `connect.ts`, `docusign.ts`, `netdocs.ts`, `toast.ts` |
| `frontend/src/ui/i18n/` | one table per language, keyed by the English text; `python3 setup/i18n.py parity` checks them |
| `frontend/src/pdf/` | the workbench (`workbench.ts`: tabs, menus, history, save), `viewer.ts`, `panels.ts` (the tab panels), `annotate.ts`, `fill.ts`, `form.ts`, `formcalc.ts`, `organize.ts`, `find.ts`, `compare.ts`, `reading.ts`, `printjob.ts`, `scan.ts`, `create.ts`, `stamps.ts`, `workspace.ts` (workspaces and layout), `recorder.ts` (recording action lists), `plugins.ts` |
| `frontend/src/tools/` | the tools in the tabs: `access.ts`, `assistant.ts`, `certsign.ts`, `content.ts`, `exports.ts`, `links.ts`, `lists.ts`, `measure.ts`, `ocr.ts`, `print.ts`, `richtext.ts`, `spell.ts`, `verapdf.ts`, `xfdf.ts` and the rest |
| `frontend/src/automation/` | the command catalogue and the descriptions agents read (`command-meta.ts`) |
| `frontend/src/dock/`, `frontend/src/dock-adapter.ts`, `frontend/src/dock-tabs.ts` | the family's shared agent dock, FormPDF's wiring of it, and the Providers and Termux agents tabs |
| `frontend/src/ext/` | extensions: the sandbox, permissions and the Extensions tab |
| `frontend/src/io/` | `api.ts` (the engine client), `events.ts`, `window-key.ts`, `android.ts` (the Android bridge) |
| `frontend/src/live/` | the live channel that brings agents' changes in |
| `frontend/src/styles/` | the tokens and stylesheets |
| `frontend/tests/window/` | the Playwright smoke test of the window |

## How it works

The workbench builds its menus as lists of command ids (`frontend/src/pdf/workbench.ts`), and `native-menu.ts` builds the macOS menu bar from the same lists. A command can be disabled with a reason (`why`), which the menu and the search show. The tabs mount their panels from `panels.ts` and the tools in `frontend/src/tools/`.

When the person applies a change, the window asks the engine for a new version and adds a step to its history, labelled with the change; an agent's change arrives on the live channel and is labelled as the agent's, which is what Undo agent turn takes back.

On Android, `frontend/src/io/android.ts` talks to the Kotlin shell: save and export go through its `save` bridge (ACTION_CREATE_DOCUMENT), Share through `share`, and Print through `print`.

## The contract

1. Every action is a command with a label, keys where it has them, and words for the search; agent-facing descriptions go in `command-meta.ts`.
2. Every label goes through the translation tables; a new string is added in English and `setup/i18n.py parity` must not get worse.
3. On Android, a file leaves the app only through the shell's bridges, never by a browser download.
4. Colours, spacing and every `z-index` come from the tokens; icons are inline `currentColor` SVG.
5. Source files carry no comments; the reasoning is in `frontend/HASHOUT_LOG.md`.

## Related

[[Architecture]] · [[Engine]] · [[Manual-Menus]]
