# Family contracts in formpdf

Four things every Form app shares, and where formpdf keeps each. The reasons are in backend HASHOUT entries 158 to 160 and frontend entries 160 to 163.

## FormPortal's folders

- `backend/app/services/formportal_paths.py`: `portal_root()`, `apps_folder(product)`, `install_path(product, channel)`, `is_portal_install(product, path)`.
- Order: `FORMPORTAL_ROOT`, the per-system root, then `app_folders[product]`, `apps_folder`, `[root]/apps` from `preferences.json`; an install's place from `installed.json`.
- Anything that reads FormPortal's records, checks an install or starts another Form app goes through this module. Never build `[root]/apps` by hand.

## AI providers

- Shape, under the settings key `providers`: `{active, list: [{id, kind, name, base_url, model, key_ref}]}`. The nine presets (opencode-zen, opencode-go, anthropic, openai, xai, google, openrouter, ollama, lmstudio) are always in the list; custom entries are `custom-N`.
- `active` may also be `off` or `agent`, formpdf's own choices; they are never list entries.
- `backend/app/services/providers.py` owns the shape, the first-start move from the old `ai` setting, keys (`ai-keys.json`, mode 600, by `key_ref`), `models()`, `wire()` and `complete()`. `services/ai.py` only picks the active entry and builds prompts.
- Wires: Anthropic uses Messages; OpenCode (id `opencode-zen`, base `https://opencode.ai/inference/openai/v1`) uses Responses for `gpt-` models, Messages at `/inference/anthropic/v1/messages` for models its list (`/inference/v1/models`) marks as Anthropic-compatible, chat completions for the rest; every other entry uses chat completions. OpenCode Go stays at `/zen/go/v1`.
- Only Ollama, LM Studio and custom entries have an editable address; a key never goes over plain http except to this computer or a local entry.
- UI: Preferences > AI in `frontend/src/ui/app-dialogs.ts` (`fillAi`, `listModels`) and the dock's Providers tab in `frontend/src/dock-tabs.ts`. Both post to `/api/ai/settings`; `/api/ai/models?id=` lists a provider's models.

## The agent dock

- Desktop entries, in order: Claude Code, Codex, OpenCode, Grok Build, Cursor, Antigravity, Ollama, plus the Providers tab. Labels exactly so; there is no Grok Bot.
- `backend/app/services/agent_programs.py` changes the shared finder's table with `agent_lookup.register` at import. Never edit `agent_lookup.py`: it is the family's shared file held to its hash.
- Missing programs sit under Not found in the dock menu with their install line (`frontend/src/dock/dock.ts` `programs`).
- Android: no terminal kinds; the Providers and Termux agents tabs (`dock-tabs.ts`, `io/android.ts` `termux*`, `MainActivity` bridge). Termux agents are listed only when Termux reports them.

## Menus and the titlebar

- One command list (`ui/commands.ts`) feeds the menu bar, shortcuts, the palette, the macOS menu bar and the Android app bar.
- Windows and Linux: the engine window is built without decorations and the workbench header is the titlebar (icon, menus, title, caption buttons, resize edges in `ui/caption-buttons.ts`). Linux only: View > Use the desktop's titlebar (`pdf-desktop-titlebar`).
- macOS: menus only in the global menu bar (`ui/native-menu.ts`). Never add a way to draw menus inside a macOS window.
- Android: no titlebar; tablet and phone fold the menus into the header's menu button, a desktop-class window keeps the menu bar (`ui/platform.ts`, `.fs-form-*`).
