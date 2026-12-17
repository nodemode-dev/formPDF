# Troubleshooting

Real failure modes from `docs/MANUAL.md`, the `CHANGELOG.md`, `BUILD_NOTES.md` and the HASHOUT logs, each with its fix. Start with `./formpdf doctor`: it checks the toolchain, the venv, the Python packages and whether ports 5198 and 8198 are free.

## Starting up

| Symptom | Cause and fix |
| --- | --- |
| "The formpdf engine is not answering yet" | the engine is not running or is starting. Run `./formpdf` (or `./formpdf backend`) and reload |
| Port in use | another FormPDF or app is on 8198 or 5198. Stop it, or set `FORMPDF_PORT` |
| The Linux AppImage crashed at start on Wayland (before v0.70.0) | it now uses the system's Wayland libraries when present; `FORMPDF_BUNDLED_WAYLAND=1` keeps the AppImage's own copies |
| On Windows, Codex or the terminal tab would not start | fixed in v0.70.0: batch-file programs, a quoted or missing `COMSPEC`, and paths with spaces are handled. Update |

## PDFs

| Symptom | Cause and fix |
| --- | --- |
| A PDF will not open | if it is password protected, enter the password when asked; otherwise it may be damaged |
| Find or extraction finds nothing | the page is a scan with no text. Use Convert, Make searchable (OCR). If the OCR section says recognition is not installed, run `./formpdf install` without `FORMPDF_NO_OCR` |
| Combine files says LibreOffice is missing | install LibreOffice from libreoffice.org; FormPDF finds it. It is not available on Android |
| A one-page document printed two pages, the second blank | fixed in v0.73.0 |
| Fonts look different in PowerPoint | the export uses the PDF's font names; PowerPoint substitutes fonts it does not have |
| A form says it skipped scripts | FormPDF never runs a form's own JavaScript; the standard calculations still work (Preferences, File Handling, Forms) |
| FormPDF closed with unsaved changes | Home offers "Reopen them"; changes you had applied come back with the Edited badge. Comments, field values and page moves not yet applied are not recovered |

## Agents

| Symptom | Cause and fix |
| --- | --- |
| An agent cannot connect | check that FormPDF is running, that the address in the Agents dialog matches the agent's config, and that Agent access (Preferences, Plugins, Outside Agents) is not Blocked. Claude Desktop needs the stdio entry (`./formpdf mcp`), not the URL |
| The HTTP address answers 403 | the client did not send the agent key. Use the stdio bridge (`./formpdf mcp`), which sends it |
| `./formpdf run` refuses a change | the command line counts as an outside agent and there is no window to ask in. Set Agent access to Allowed in the window, then run it on files in the folders agents may use |
| A question about an agent's change disappeared | unanswered questions expire after 90 seconds; Deny also stops FormPDF asking about that tool for two minutes |
| Agent access went back to Ask | a saved setting or an agent program's place was changed outside the app, so FormPDF treats it as Ask. Set it again in the window |
| An agent's change went wrong | Edit, Undo agent turn (Alt+Mod+Z), or Undo turn in the status bar. Nothing is on disk until someone saves |

## Android

| Symptom | Cause and fix |
| --- | --- |
| `setup/build_android` stopped while fetching the Chaquopy runtime | a busy Maven Central answered 429. Since v0.73.1 it tries Google's mirror and checks the pinned SHA-256 |
| `setup/build_android` stopped installing the NDK, and the release had no APK | fixed in v0.72.1; the script installs the NDK and says plainly if that fails |
| A new version will not install over the old one | an APK signed with the debug key cannot replace one signed with the release key, or the other way round. Remove the old app first |
| The app says the WebView is too old | update Android System WebView from the Play Store |
| OCR, Office files, terminals, Cursor or Antigravity show as not available | they need programs Android does not have; use the desktop app |
| The Termux agents tab shows setup steps | allow FormPDF to run commands in Termux and set `allow-external-apps=true` in Termux's properties file, then restart Termux |

If none of this helps, open an issue with the version, the operating system and what happened. Never paste a key.

## Related

[[Getting-Started]] · [[Manual-Agents-and-Assistant]] · [[Android]]
