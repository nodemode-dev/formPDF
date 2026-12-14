# android HASHOUT_LOG

Living log for the Android shell, _v0.72.0. The Kotlin carries no comments; the reasons live here, anchored by file and symbol.

## Org navi map

```
settings.gradle.kts, build.gradle.kts   one app module; AGP 8.13.2, Kotlin 2.2.21, Chaquopy 17.2.0
app/build.gradle.kts                    version from src-tauri/tauri.conf.json or -PformpdfVersion, arm64-v8a, signing, chaquopy block
app/src/main/AndroidManifest.xml        one activity, PDF VIEW and SEND filters, FileProvider, loopback-only cleartext
app/src/main/java/ai/nodemode/formpdf/  FormpdfApp (owns Engine), Engine (Python once per process), MainActivity (WebView, bridge), Files
staged/                                 written by setup/build_android, never committed: python sources, wheels, venv, site
```

## 1. A plain Android shell around Chaquopy, not Tauri mobile · _v0.72.0, logged 2026-12-14 (the whole folder)

kind: feat · logged: v0.72.0 · 2026-12-14 · closes nodemode-dev/formPDF#27

FormCut's phone app is a Tauri 2 mobile shell that opens the formcut running on a computer. FormPDF's issue asks for the app on the device itself (tablets, DeX, Chromebooks), so the engine has to run there. Tauri mobile has no way to run a Python sidecar, and the window only needs a WebView pointed at the engine, so a Kotlin activity with Chaquopy's Gradle plugin does the whole job with no Rust, no NDK build of the shell and no generated project to patch after `tauri android init`. The window never sees `__TAURI_INTERNALS__`, so it runs as its browser build plus the bridge of frontend entry 157.

## 2. Engine: once per process, off the main thread · _v0.72.0 (Engine.whenReady; FormpdfApp.engine)

`Python.start` and the engine's imports take seconds on a phone, so they run on one worker thread and the result is posted back. The `Engine` lives on the `Application`, not the activity, so an activity that is recreated, or a second window, reuses the running engine and its key. Every caller queued before the first answer gets the same result.

## 3. The window key is given only to the engine's own pages · _v0.72.0 (MainActivity.open addDocumentStartJavaScript, ours, onPage)

Any app on the device can connect to 127.0.0.1, so the engine's window key matters as much as on a computer. The app sets `window.__FORMPDF_WINDOW_KEY` with `WebViewCompat.addDocumentStartJavaScript` limited to the engine's origin, the same thing the desktop shell's initialization script does, and every page load gets it again, so a reload or a recreated WebView never needs the one-time claim. A WebView too old for start-of-document scripts gets a message instead of a window without its key. Navigation to any other address opens the device's browser, and every bridge call checks that the WebView is still on the engine's origin and that the path is inside the app's `Formpdf` folder before it touches a file.

## 4. No reload on resize, rotation or a keyboard · _v0.72.0 (AndroidManifest configChanges, layout; MainActivity insets)

On DeX and ChromeOS a window is resized freely, and by default Android recreates the activity, which would reload the window and drop the open document's state. The activity declares every configuration change it can handle, so the WebView only reflows. `resizeableActivity` and the `layout` element give a large default window. With target SDK 35 the app draws edge to edge, so the root pads itself by the system bars, the cutout and the keyboard. The WebView starts invisible on a black root and is shown once its first page finished, so there is no white flash before the window's own pre-paint theme.

## 5. Files in and out · _v0.72.0 (MainActivity.take, hand, chooser, saver, Bridge; Files.bringIn, copyOut; PdfPrintAdapter)

A PDF opened from another app arrives as a `content:` address the engine cannot read, so `Files.bringIn` copies it to `Formpdf/Inbox` under its display name (made safe, numbered when taken) and hands the path to the window as `?open=` or `__formpdfOpen`. The file chooser uses `ACTION_OPEN_DOCUMENT` with the accept types the page asked for, several at once when the input allows it. Save asks with `ACTION_CREATE_DOCUMENT`, copies, and deletes the staged copy; share grants a FileProvider address for `Formpdf/Exports` only; print hands the PDF itself to Android's print system, which lays it out.

## 6. Signing and versions · _v0.72.0 (app/build.gradle.kts signingConfigs, versionCode)

A release build is signed with the key named by `FORMPDF_ANDROID_KEYSTORE` and its three companions, and with the debug key otherwise, as FormCut's APK is, so the release needs no secret to build. `versionCode` is major times a million plus minor times a thousand plus patch, so every release installs over the one before it.
