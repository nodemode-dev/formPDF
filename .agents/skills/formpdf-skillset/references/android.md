# The Android app

The Android app is the same engine and the same window as the desktop app. Read this before changing anything under `android/`, `backend/formpdf_android.py`, `backend/requirements_android.txt`, `frontend/src/io/android.ts` or `setup/build_android`. The reasons behind each choice are in `android/HASHOUT_LOG.md`, backend entry 156 and frontend entries 157 and 158.

## Shape

| Part | File | Role |
| --- | --- | --- |
| Engine entry | `backend/formpdf_android.py` | `start(home, dist, notices)` sets the `FORMPDF_*` variables (`FORMPDF_PLATFORM=android`), runs uvicorn in a thread on a free loopback port with asyncio, h11 and wsproto, returns the address and the window key on two lines |
| Platform switch | `backend/app/core/config.py` `is_android()` | the one engine-side test; `/api/version` and `/api/capabilities` report it |
| Packages | `backend/requirements_android.txt` | what Chaquopy installs for Python 3.13 on arm64-v8a; older pins where Chaquopy's Pillow, lxml and cryptography require them |
| Shell | `android/app/src/main/java/ai/nodemode/formpdf/` | `Engine` (Python once per process), `MainActivity` (WebView, key injection, file chooser, open, save, share, print), `Files` |
| Window bridge | `frontend/src/io/android.ts` | `onAndroid()`, `androidSave`, `androidShare`, `androidPrint`; settles through `window.__formpdfAndroidDone` |
| Build | `setup/build_android`, `setup/android_wheels.py`, `setup/notices_android.py` | frontend, the pydantic-core wheel, staging into `android/staged/python`, notices, Gradle |

## Rules

- A window feature that needs a desktop program (terminals, the desktop agent programs, OCR, LibreOffice) is disabled on Android with a translated reason string such as "Not available on Android", never hidden by a new untranslated one. Check `onAndroid()` in the window; `config.is_android()` in the engine.
- The agent dock does mount on Android, with no terminal kinds and two app tabs: Providers and Termux agents (`frontend/src/dock-tabs.ts`). Termux agents go through the bridge (`termuxState`, `termuxAllow`, `termuxCheck`, `termuxRun`); only `claude`, `codex`, `opencode` and `grok` are ever run, and only after Termux reports them.
- Layout follows `window.__FORM_PLATFORM__` (`os`, `form` = desktop, tablet or phone), injected at document start by `MainActivity` and updated with a `form-platform` event; `frontend/src/ui/platform.ts` turns it into `fs-form-*` classes. Style for a form factor with those classes and the existing tokens, never with a user-agent test.
- `minSdk` is 34 (Android 14), `targetSdk` and `compileSdk` 35. Signing reads `FORMAI_ANDROID_*` first and `FORMPDF_ANDROID_*` as fallbacks.
- Anything that hands a file to the device goes through the bridge: write the blob to the engine with `pdfApi.write`, then call the bridge with the returned path. The shell refuses paths outside its `Formpdf` folder and calls from any other origin.
- A new Python dependency needs an Android wheel for `cp313` `android_24_arm64_v8a` (Chaquopy's repository or PyPI), a pure-Python wheel, or a build step in `setup/android_wheels.py`. Pin it in `requirements_android.txt` at a version that runs on that set, and run the engine suite against the set (the `android-engine` CI job does).
- The activity handles every configuration change itself; never let a resize or rotation recreate it, because that reloads the window.
- The APK's notices are generated each build from what pip installs for Android. A component with no licence file in its wheel gets a folder in `setup/licence_texts/android/`, not in `licence_texts/python`.

## Build and check

```text
setup/build_android 0.73.0        release-dist/formpdf-0.73.0-android-arm64.apk
```

Without a device, check the engine side on Linux with Python 3.13 and `pip install -r backend/requirements_android.txt`, start `formpdf_android.start` from `android/staged/python`, and drive the served window in Chrome with a stand-in `window.FormpdfAndroid` that records its calls and with `showSaveFilePicker` deleted, as the WebView has none.
