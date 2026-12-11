# Changelog

FormPDF's releases from 0.70.0 on. Earlier releases are described in their release commits and in `backend/HASHOUT_LOG.md` and `frontend/HASHOUT_LOG.md`.

## 0.71.0

Agents get a safer, stricter way in: the window owns its key, outside agents need FormPDF's agent key, and every change an agent asks for is shown to you before it happens.

### New

- Agents: FormPDF keeps a folder that agents may use without asking (`Formpdf/Agent`), with Exports and any folders you add in Preferences. A file anywhere else, or replacing a file that is already there, is asked about every time.
- Agents: the question FormPDF asks shows the tool and everything it was given, with passwords hidden. Always allows that one tool until FormPDF restarts, and never for signing, protecting, unlocking, window commands or replacing a file.
- Grok: `./formpdf agents install` now sets Grok up for your user account too, so Grok finds FormPDF in any folder, not only the FormPDF folder and the folder you ran it from.
- Agents and MCP dialog: a Grok tab with the lines for `~/.grok/config.toml`.

### Improved

- In a narrow window, or at an interface size of 125 to 150%, the workbench's top bar makes room: the brand name and the View only label give way first, then the menus fold into one Main menu button that opens File to Help, then the document's name and the Save label.

### Changed

- The window claims its key once, from the address the launcher prints, and pictures and pages load through signed addresses. An outside program that calls FormPDF's MCP address without the agent key is refused.
- The setup lines for Claude Code, Codex and Cursor in the Agents and MCP dialog and in the manual start `formpdf mcp`, which sends the agent key. Lines copied from an earlier version point at the bare address and are refused now; copy them again, or run `./formpdf agents install`.

### Fixed

- Workbench: the Edited chip no longer covers the Undo button, and the menu bar no longer runs into the document's name, in a narrow window.
- Agents: a file deleted and written again under the same name while FormPDF was asking about it is no longer taken; FormPDF says it changed.
- Agents and MCP dialog: Claude Desktop's tab no longer runs into the edge of the tab row.

## 0.70.0

### Added

- Grok (xAI's Grok Build, the `grok` program) is the fifth agent program beside Claude Code, Codex, Cursor and Antigravity: a tab in the agent dock connected to FormPDF's tools, a Grok program setting in Preferences, Agents, and `./formpdf agents install` writes the `.mcp.json` it reads.
- Install buttons in the agent dock: a program that is not on this computer gets an Install button that runs its maker's own install command for this system in a dock tab, with the command shown, and opens the program when it is done. The Window menu and the palette have Install Claude Code, Codex, Cursor, Antigravity and Grok.
- The Form family's 26 themes: FormPDF's own 13 and FORM-DARK, Studio Dark, NodeMode Dark, Light, GitHub Dark, Midnight Blue, Forest, Sand, AMOLED Black, Paper, Mist, Sage and Blossom. A new install starts on FORM-DARK with FormPDF's accent `#ff5d7a`. Existing users keep their saved theme and accent and can switch at any time in Preferences, Interface; a saved Ember, Violet Haze, Slate, Mono Ink, Deep Ocean, Rose Noir, Terminal Green or High Contrast keeps applying.
- Interface size: 75, 90, 100, 110, 125 or 150%, or any size from 50 to 200%, in Preferences, Interface, and Interface Zoom In, Interface Zoom Out and Interface Actual Size in View and the palette. The desktop app uses the window's own page zoom, so text stays sharp, and the size applies before the window first shows.
- Linux AppImage: FormPDF adds itself to the applications menu with its icons the first time it starts, says so once with a Remove button, and Preferences, General can turn this off at any time.

### Changed

- The agent dock is the family's 2.3.1 and opens on Claude Code when it is installed. The shared agent finder is 1.2.0.
- Chat always sends your message to Claude Code on standard input, never on its command line.
- Text on accent-coloured buttons and tabs turns black or white by contrast, so it stays readable with any accent. AMOLED Black is true black on every background and panel.
- Home's side panel header reads FormPDF by nodemode.ai, and its Agents row shows all five program names.

### Fixed

- Linux AppImage no longer crashes at start on Wayland desktops; it uses the system's Wayland libraries when present; FORMPDF_BUNDLED_WAYLAND=1 keeps the AppImage's own copies; deb, rpm and Flatpak are not affected.
- Windows: Codex starts when its program is a batch file the command interpreter would otherwise refuse its settings for; `./formpdf claude` passes its settings in a private file instead of on the command line; the terminal tab starts PowerShell or cmd.exe when `COMSPEC` is quoted or names a missing file; a program path and a data folder that both have spaces start through short names.
- In a narrow window the workbench's tabs no longer show through the All tools button.
