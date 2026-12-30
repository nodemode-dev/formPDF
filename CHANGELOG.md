# Changelog

FormPDF's releases from 0.70.0 on. Earlier releases are described in their release commits and in `backend/HASHOUT_LOG.md` and `frontend/HASHOUT_LOG.md`.

## 0.75.2

A small fix for building the app.

### Fixed

- The Intel Mac app carries one OpenSSL that fits signing and encryption. Before, two versions with the same name met while the app was packed, and the build stopped at its self-check.
- A build that stops at the self-check now says which part is missing.

## 0.75.1

A small fix for building the app.

### Fixed

- The desktop app builds on an Intel Mac that has a newer Python beside 3.12. On Intel and AMD processors the install scripts take Python 3.12 when it is there, the one the translation engine is made for.

## 0.75.0

FormPDF translates a PDF into a copy that keeps its layout, and cites from your FormCite library.

### New

- Translate tab: the PDF as sentences beside its pages. Type a translation or take a suggestion, confirm it, and the page shows where the sentence stands. The original PDF is never changed.
- Build translated copy makes a new PDF with the translations in place of the text. Text that needs more room gets smaller, down to 80%, and the places where it still does not fit are listed by page, with sentences that have no translation, signatures that were left out and letters no font on your computer draws.
- A memory of what you translated before, a list of your own terms, and checks for missing marks, different numbers, unused terms, punctuation and length. XLIFF, TMX and TBX files go in and out, and terms also come in from CSV.
- Machine translation on your own computer is optional. A model is downloaded only when you ask for one, with its licence and size shown first: M2M100 for any two of 41 languages (973 MB), or a smaller OPUS-MT model for one direction. Without a model everything else in the tab works.
- The copy can be in Arabic, Hebrew, Chinese, Japanese or Korean, also from a language written the other way.
- Citations in Edit PDF: search your FormCite library and cite in the text you are typing, on the page or in a comment, add a bibliography, and change the style or language of all of them later. FormPDF can also look for the open PDF in FormCite or add a record of it. Connect once in Preferences, Plugins; FormCite must be running on the same computer.
- Citations stay citations in a translated copy, and are written in the copy's language when FormCite is running.
- Agents and the command line translate too: the actions `translation`, `translate` and `to_xliff`, and `./formpdf translate`. They follow Agent access and the folders agents may use.

There is no machine translation on Android, and the translated copy has been tried on Linux only. A scan needs Make searchable (OCR) before it can be translated. Words inside a nested drawing, or in a font that does not say which characters it draws, keep their own language, and the notes under the copy name the page.

## 0.74.2

A fix release for redaction, saving, signatures and forms.

### Fixed

- Redaction also removes content from picture transparency, pages that share resources, screen reader descriptions, linked text boxes and the XFA copy of a form. A curve or signature only partly under a box now stops the redaction and says so.
- Recent PDFs opens the version you last saved. Saving asks before it removes a password or replaces a file that changed outside the app, merged PDFs keep the password, and an agent cannot replace a protected file with an open copy.
- Closing with unsaved work asks first, and a change made while a slow action runs is kept.
- Unapplied work is offered again after a quit that could not ask, and a window that stops answering can still be closed. You are told if the engine stops.
- A signed file whose comment was altered reads as invalid; a comment added elsewhere no longer breaks a good signature.
- Form text prints, flattens and converts to PDF/A as typed, including Arabic, Hebrew and Japanese. Flatten keeps every field as it looked, and dropdowns show option names.
- Inserted and split pages keep their form fields, split files keep their bookmarks, and duplicated pages keep their comments and links.
- CMYK pictures keep their colours, every TIFF page is kept, and editing a paragraph keeps real hyphens.
- The terminal panel recovers from dropped connections, long pastes no longer freeze the app, and shell tabs in the Linux app use your own libraries.
- Right-clicking selected text offers the system menu again, and menus open in place in a zoomed browser tab.
- On Windows, programs you open from FormPDF stay open after you quit it. On an Intel Mac, installing from source includes text recognition.

## 0.74.1

A small fix release.

### Fixed

- Right-clicking the window no longer opens the browser's menu (Back, Refresh, Save as, Print). Text fields, form fields on a page and the terminal keep Cut, Copy and Paste.
- In the desktop app the same holds inside a panel that an extension draws.

## 0.74.0

FormPDF keeps your theme, sizes and choices between starts, has a safer start on Windows, works from the keyboard in every menu, and lets agents reach an installed copy with one command.

### New

- `formpdf-engine run mcp` starts FormPDF's tools for Claude Desktop and other MCP programs from an installed copy, with no source folder. It lists the tools while FormPDF is closed and opens FormPDF when a tool needs it. `run mcp --check` prints one line: the version and how many tools there are. From the source folder it is `./formpdf run mcp`; `mcp` alone still works.
- Home's side panel can be made wider or narrower by dragging its edge, or hidden with the arrow on it. Double-click the edge for the usual width.
- Thirteen more themes in Preferences, so all 26 of the Form family's are there: Graphite, Dusk, Fjord, Aurora, Cocoa, Ember, Violet Haze, Slate, Mono Ink, Deep Ocean, Rose Noir, Terminal Green and High Contrast.
- Menus from the keyboard: Alt or F10 goes to the menu bar, Alt with a menu's first letter opens it, and the arrows, Enter, Escape and the first letters of a row work in every menu.
- A gear at the right end of the title bar opens Preferences.
- Preferences, Plugins has Show agent dock tour again.
- The Preferences window can be moved by its top bar and opens where you left it. Up, Down, Home and End move through its sections.

### Improved

- Opening Preferences no longer reads your saved AI keys from the system keychain. A key is read when its provider is about to be used.
- The API key field in Preferences shows the last four characters of a saved key, so you can tell which one it is.
- NetDocuments and DocuSign sign-ins are encrypted on computers with no system keychain. One saved in plain text by an earlier version is encrypted the first time it is used.

### Fixed

- The desktop app forgot the theme, panel sizes and other choices kept in the window at each start. They stay now, also after an update.
- The agent dock's tour came back at every start. It shows the first time you open the dock and then never again by itself.
- Windows: two ways a start could hang are closed. The engine no longer asks a Windows service (WMI) that may never answer, and nothing it loads or starts can wait on the pipe to its window, which stopped FormWav on one PC. Neither was reported for FormPDF.
- Windows: the engine is installed as a folder and no longer unpacks itself at every start, which virus scanners could hold up.

## 0.73.1

A small fix release.

### Fixed

- Android: the app builds again. The download of the Python runtime it carries could be refused by a busy server, which stopped the build; it now tries a second copy of the same file and checks that the file is exactly the expected one.

## 0.73.0

A one-page PDF prints on one page again, and FormPDF joins the Form family's shared setup: more AI providers, a fuller agent dock, its own titlebar on Windows and Linux, and an Android app for Android 14 and newer with agents through Termux.

### New

- AI providers: Preferences > AI offers OpenCode, OpenCode Go, Anthropic, OpenAI, xAI, Google, OpenRouter, Ollama and LM Studio, and any OpenAI-compatible provider you add with its name, address, key and model. List models fills the model field from the provider's own list.
- Agent dock: OpenCode and Ollama join Claude Code, Codex, Grok Build, Cursor and Antigravity. Programs that are not on the computer are listed under Not found with their install line and an Install button.
- Agent dock: a Providers tab chooses the provider the AI tools use and opens the Assistant.
- Window: on Windows and Linux FormPDF draws its own titlebar with the menus, the document's title, and minimise, maximise and close, and the window resizes from every edge. On Linux, View > Use the desktop's titlebar brings the desktop's frame back.
- Android: the agent dock opens with Providers and Termux agents. Claude Code, Codex, OpenCode and Grok Build start in Termux when Termux has them; the tab explains the two setup steps Termux needs.
- Android: a desktop window (DeX, a Chromebook, a large screen with a mouse) gets the desktop layout, a tablet gets touch-sized controls, and a phone gets one column; all of them keep the whole menu row, which scrolls sideways when narrow.
- AI keys are kept in the system keychain, or in an encrypted file where there is none (sealed with the Android Keystore on Android). Keys saved by earlier versions move there on first use.
- Android: other Form apps signed with the same key (FormMCP, FormPortal, form.ext) can find FormPDF's engine on the device.

### Changed

- Your earlier AI setting moves to the new provider list on first start: Anthropic, OpenAI or the model on this computer, with its model and key.
- Grok is called Grok Build everywhere.
- macOS: the menus are always in the menu bar at the top of the screen; the Menus in Window option is gone.
- Android: the app now needs Android 14 or newer.
- Build: the Android release key is read from the family's `FORMAI_ANDROID_*` names; the `FORMPDF_ANDROID_*` names still work.

### Fixed

- Print: a one-page document printed as two pages, the second one blank. The printed page now matches the sheet exactly, at any interface size, and the page count printed equals the document's (#30).
- Android: the print dialog shows the document's own page count instead of working it out.

### Known issues

- Android: terminals inside FormPDF, Cursor and Antigravity stay on the desktop apps.
- Android: a Termux agent opens in Termux, not inside FormPDF.

## 0.72.1

A small fix release: the Android app now builds on the release machines.

### Fixed

- Android: the release build stopped while installing the Android NDK, so 0.72.0 shipped without its APK. It now installs the NDK and says plainly if that fails.
- Build: `setup/build_android` also runs on a Mac.

## 0.72.0

FormPDF comes to Android: tablets, Samsung DeX, Chromebooks with Arm processors, and phones.

### New

- Android: an app with the same window and the same engine as the desktop app. The engine runs inside the app, so PDFs never leave the device.
- Android: FormPDF is offered when you open a PDF from Files, Drive, a mail attachment or any other app, and Share to FormPDF opens it too.
- Android: saving and exporting use Android's save sheet, so a file can go to the device, an SD card or any cloud storage the device has; printing uses Android's print system.
- Android: resizing a DeX or ChromeOS window, rotating a tablet or connecting a keyboard reflows the window without reloading it.
- Build: `setup/build_android` builds the APK, signed with the release key when one is set and with Android's debug key otherwise.

### Fixed

- Workbench: in a window narrower than 1024 pixels, and on a tablet held upright, the page no longer drops into the bottom corner under an empty area; it fills the free width with the side panel beside it.

### Known issues

- Android: the agent dock, terminals and agent programs, OCR and Office to PDF stay on the desktop apps and show as not available.
- Android: the app needs a 64-bit Arm device; Intel and AMD Chromebooks are not covered yet.
- Android: Save always asks where to save, even for a file you opened from another app.
- Android: until the release is signed with a release key, a new version may not install over the last one; remove the old app first.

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
