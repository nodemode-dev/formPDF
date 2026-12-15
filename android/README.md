# FormPDF for Android

FormPDF on Android tablets, Samsung DeX, Chromebooks and other large-screen Android devices, and on phones. It is the same window and the same engine as the desktop app, so every tool the window has works the same way.

## How it works

| Part | What it is |
| --- | --- |
| Engine | `backend/` unchanged, run inside the app by Chaquopy (Python 3.13). `backend/formpdf_android.py` starts it on `127.0.0.1` at a free port, in a thread of the app's own process. |
| Window | `frontend/dist`, served by the engine and shown in an Android WebView. |
| Window key | The engine hands its key to the app, which gives it only to pages from the engine's own address (a document-start script limited to that origin), as the desktop shell does. Other apps on the device cannot use the engine without it. |
| Shell | `app/src/main/java/ai/nodemode/formpdf/`: `MainActivity` (the WebView, opening files, saving, sharing, printing), `Engine` (starts Python once per process) and `Files`. |
| Packages | `backend/requirements_android.txt`. Pillow, lxml, cryptography and cffi come from Chaquopy's repository, pypdfium2 from PyPI, pydantic-core is built by `setup/android_wheels.py`, the rest are pure Python. |

The engine's data lives in the app's private storage (`files/Formpdf`), with the same folders as `~/Formpdf` on a computer.

## What Android adds

- Open a PDF from Files, Drive, a mail attachment or any app: FormPDF is offered for PDFs, and Share to FormPDF works too.
- Save and export go through Android's own save sheet, so a file can go to the device, an SD card or any cloud provider the device has.
- Print uses Android's print system, so any printer or Save as PDF the device offers works.
- Resizing a DeX or ChromeOS window, rotating a tablet or plugging in a keyboard never reloads the window.
- The window knows its form factor: before its first script runs, the app sets `window.__FORM_PLATFORM__ = {os: "android", form}`, where form is `desktop` (at least 1024 dp wide with a mouse or touchpad), `tablet` (at least 600 dp) or `phone`, and fires `form-platform` when that changes. Tablet gets touch-sized controls and phone gets one column; every form factor keeps the whole menu row, scrolling sideways when narrow.
- The agent dock opens with two tabs: Providers (the AI provider the Assistant and the other AI tools use) and Termux agents.

## Agents through Termux

Claude Code, Codex, OpenCode and Grok Build run on the device inside [Termux](https://termux.dev). The Termux agents tab:

1. checks that Termux is installed;
2. asks for Termux's Run commands in Termux permission (`com.termux.permission.RUN_COMMAND`) with an Allow button;
3. asks Termux, with a background `RUN_COMMAND` whose answer returns through a pending intent, which of `claude`, `codex`, `opencode` and `grok` it has, and lists only those with a Start button; each starts in a new Termux session;
4. when Termux does not answer, shows the line that turns on `allow-external-apps=true` in `~/.termux/termux.properties`.

The agents are installed inside Termux (for example `pkg install nodejs` then `npm install -g @anthropic-ai/claude-code`). Ollama is reached by its address as a provider, on another computer or in Termux. Cursor and Antigravity have no Android build and never appear.

## What stays on the desktop

Terminals inside FormPDF, Cursor, Antigravity, the MCP server for outside agents, OCR and Office to PDF through LibreOffice need programs Android does not have. Their commands show as not available.

## Build

```bash
setup/build_android 0.73.0
```

It needs Java 17 or newer, the Android SDK (`ANDROID_SDK_ROOT`), Node 22, Python 3.13 as `python3.13` and Rust with the `aarch64-linux-android` target; it installs NDK 28.2 unless `NDK_HOME` names one. The result is `release-dist/formpdf-<version>-android-arm64.apk`, signed with the family's release key when `FORMAI_ANDROID_KEYSTORE` (a path), `FORMAI_ANDROID_KEYSTORE_PASSWORD`, `FORMAI_ANDROID_KEY_ALIAS` and `FORMAI_ANDROID_KEY_PASSWORD` are set, and with Android's debug key otherwise. The older `FORMPDF_ANDROID_*` names still work as fallbacks.

## Requirements

- Android 14 (API 34) or newer, 64-bit Arm (`arm64-v8a`): Samsung DeX, Arm tablets and phones, and Arm Chromebooks. Intel and AMD Chromebooks are not covered yet, because pypdfium2 publishes no x86_64 Android build.
- Android System WebView recent enough to run start-of-document scripts (any version from the last several years). An older one gets a message asking to update it.
