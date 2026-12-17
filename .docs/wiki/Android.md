# Android

FormPDF for Android (since v0.72.0) is the same window and the same engine as the desktop app in one APK, for Android 14 (API 34) or later on 64-bit Arm (arm64-v8a). Chaquopy runs the engine's Python inside the app on 127.0.0.1 at a free port, and an Android WebView shows the window the engine serves. It is a plain Kotlin shell, not Tauri mobile, because the engine has to run on the device. FormPDF's shell is the frame the other Form apps' Android shells were copied from. The build is **in testing**: the APK is in the v0.73.1 release, but it has not been run on a device or emulator (`BUILD_NOTES.md`). `android/README.md` and `android/HASHOUT_LOG.md` are the shell's own notes; the user-facing page is [[Manual-Android]].

## Layout

| Path | What lives there |
| --- | --- |
| `android/app/src/main/java/ai/nodemode/formpdf/MainActivity.kt` | the WebView, the form factor, the window key given only to the engine's origin, opening files, and the bridge: `save` (ACTION_CREATE_DOCUMENT), `share`, `print`, and the Termux calls |
| `android/app/src/main/java/ai/nodemode/formpdf/Engine.kt`, `FormpdfApp.kt` | Python started once per process, off the main thread, held by the application |
| `android/app/src/main/java/ai/nodemode/formpdf/Files.kt` | copying an opened or shared PDF into the engine's storage |
| `android/app/src/main/java/ai/nodemode/formpdf/Termux.kt`, `EngineProvider.kt` | the family's shared Termux bridge and engine discovery |
| `android/app/build.gradle.kts` | minSdk 34, targetSdk and compileSdk 35, arm64-v8a, the version from `src-tauri/tauri.conf.json`, signing, the Chaquopy block |
| `android/app/src/main/AndroidManifest.xml` | one activity, PDF VIEW and SEND filters, the FileProvider, loopback-only cleartext |
| `backend/formpdf_android.py` | the engine's Android entry |
| `backend/requirements_android.txt` | the engine's packages for Android (Pillow, lxml, cryptography and cffi from Chaquopy's repository, pypdfium2 from PyPI, pydantic-core built here) |
| `frontend/src/io/android.ts` | the window's side of the bridge |
| `setup/build_android`, `setup/android_wheels.py`, `setup/notices_android.py` | the build, pydantic-core and the Chaquopy runtime, and the Android notices |

## How the APK is built

```sh
setup/build_android 0.73.1
```

It needs Java 17 or newer, the Android SDK (`ANDROID_SDK_ROOT`), Node 22, Python 3.13 as python3.13 and Rust with the `aarch64-linux-android` target; it installs NDK 28.2 unless `NDK_HOME` names one, and runs on Linux and macOS. The Chaquopy runtime comes from Maven Central or Google's mirror of it and must match a pinned SHA-256 (since v0.73.1). The result is `release-dist/formpdf-<version>-android-arm64.apk`, signed with the family's release key when `FORMAI_ANDROID_KEYSTORE`, `FORMAI_ANDROID_KEYSTORE_PASSWORD`, `FORMAI_ANDROID_KEY_ALIAS` and `FORMAI_ANDROID_KEY_PASSWORD` are set (the `FORMPDF_ANDROID_*` names still work), and with the debug key otherwise. The build writes a staged folder inside `android/`, which is never committed.

In a release, formcompiler's android extra runs `setup/build_android "$FORMCOMPILER_VERSION"`. It is experimental, so a failure does not block the desktop release (v0.72.0 shipped without its APK that way). The repository's CI has an `android-engine` job that installs `backend/requirements_android.txt` on Linux and runs the engine's selfcheck, the Android entry and the test suite; it does not build the APK.

## What works and what does not

| In the APK (as written; not tried on a device) | Not available on Android |
| --- | --- |
| every workbench tab and Home | OCR (Make searchable) |
| saving and exporting through ACTION_CREATE_DOCUMENT, Share, Android printing | Office files in Combine files (no LibreOffice) |
| the Assistant with any provider; Providers and Termux agents in the dock | terminals inside FormPDF, Cursor, Antigravity, the MCP server for outside agents |

## Saving through ACTION_CREATE_DOCUMENT

Every save and export goes through ACTION_CREATE_DOCUMENT. The window hands the file to the engine's storage, then `frontend/src/io/android.ts` calls the shell's `save` bridge method with its path, name and type; `MainActivity.kt` opens Android's create-document sheet with that name and type, the person picks the place (the device, an SD card or a cloud provider), and the shell copies the file there. Every bridge call checks that the WebView is on the engine's origin and that the path is inside the app's Formpdf folder. Save always asks, even for a file opened from another app. Share uses ACTION_SEND with the same file, and Print hands it to Android's print system.

## Termux

The Termux agents tab (`frontend/src/dock-tabs.ts`) checks for Termux, asks for its Run commands permission, asks Termux with a background `RUN_COMMAND` which of claude, codex, opencode and grok it has, and lists those with Start; each opens in a new Termux session. When Termux does not answer it shows how to set `allow-external-apps=true`.

## The contract

1. A file leaves the app only through ACTION_CREATE_DOCUMENT, ACTION_SEND or the print system; nothing writes to shared storage directly.
2. The window key is given only to pages from the engine's own origin; a WebView too old for start-of-document scripts gets a message instead of a window without its key.
3. Changing the shared files (`Termux.kt`, `EngineProvider.kt`) happens in step with the other Form apps.
4. Nothing is downloaded and run at run time.

## Related

[[Architecture]] · [[Releasing]] · [[Manual-Android]]
