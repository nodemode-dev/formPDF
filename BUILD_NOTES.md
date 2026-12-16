# FormPDF build notes

How each part of FormPDF is built and checked, and what the last check found. Times are US Eastern.

## Parts and their builds

| Part | Folder | Build | Check |
| --- | --- | --- | --- |
| Window | `frontend/` | `npm ci`, then `npm run build` (TypeScript check, then Vite into `frontend/dist`) | `npm run typecheck`; `python3 setup/i18n.py parity` must not get worse |
| Engine | `backend/` | a venv with `requirements.txt` (plus `requirements_ocr.txt` for OCR) | start `python -m uvicorn app.main:app --port <free port>`, then the MCP server answers `initialize` and `tools/list` through `python3 setup/mcp_stdio.py` |
| Desktop | `src-tauri/` | `./build_app` (`build_app.bat` on Windows) freezes the engine and builds the Tauri app | `cargo check` in `src-tauri/` |
| Android | `android/` | `setup/build_android <version>` into `release-dist/formpdf-<version>-android-arm64.apk` | the APK builds; see `android/README.md` |

Releases are built by formcompiler (`apps/formpdf.json`), which reads the version from `src-tauri/tauri.conf.json` and runs `setup/build_android` as its `android` extra.

## Android

- Versions: AGP 8.13.2, Kotlin 2.2.21, Chaquopy 17.2.0, Gradle 8.14.3, Python 3.13 in Chaquopy, NDK 28.2.13676358, Java 17.
- `minSdk 34`, `targetSdk 35`, `compileSdk 35`, `arm64-v8a` only; `applicationId ai.nodemode.formpdf`.
- Signing: `FORMAI_ANDROID_KEYSTORE`, `FORMAI_ANDROID_KEYSTORE_PASSWORD`, `FORMAI_ANDROID_KEY_ALIAS`, `FORMAI_ANDROID_KEY_PASSWORD`, each falling back to its `FORMPDF_ANDROID_*` name; Android's debug key when none is set.
- On a machine that builds several Form APKs, take the shared lock first: `flock /home/claude/sprint/apk.lock setup/build_android <version>` (two cores build one APK at a time).
- `android/staged/` is written by the build and never committed.

## Last check: 0.73.0 (feat/android-suite-0.73.0, 2026-12-15)

- Window: `npm ci` and `npm run build` passed; `tsc --noEmit` clean.
- Translations: `python3 setup/i18n.py parity` gives 101 missing per language, down from 104 on 0.72.1, and no broken placeholders.
- Engine: installed `requirements.txt` into a venv with Python 3.13, imported `app.main`, started it on a free port and stopped it. Through `setup/mcp_stdio.py`, `initialize` answered `formpdf` and `tools/list` listed 15 tools. The provider migration was run on an old `ai` setting (local on port 1234 with a key): it became the LM Studio entry with its model and key, the picture server stayed, and adding, editing and removing a custom provider worked.
- Desktop and Android: see the pull request's Checks for `cargo check` and the APK build of this version.
- Not run here: the desktop app on macOS, Windows or Linux, printing to a real printer, and the APK on a device (no device or emulator in the build machine).
