# Changelog

FormPDF's releases from 0.70.0 on. Earlier releases are described in their release commits and in `backend/HASHOUT_LOG.md` and `frontend/HASHOUT_LOG.md`.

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
