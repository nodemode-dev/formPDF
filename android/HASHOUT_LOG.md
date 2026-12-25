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

## 7. Android 14 and the family's signing names · _v0.73.0, logged 2026-12-14 (app/build.gradle.kts minSdk, signing())

kind: feat · logged: v0.73.0 · 2026-12-14

The suite's floor is Android 14 (API 34), because its security support is due to end in March 2027 and nothing older is supported; FormPDF moves up from 26 with the rest. One release key signs every Form APK, so the names are the family's, `FORMAI_ANDROID_KEYSTORE`, `_KEYSTORE_PASSWORD`, `_KEY_ALIAS` and `_KEY_PASSWORD`; `signing()` takes each FORMAI_ name first and the older FORMPDF_ name when it is unset, so a runner still passing the FormPDF names keeps signing. The wheel step still compiles pydantic-core for API 24 (`setup/android_wheels.py`): a native library built for a lower API runs on a higher one, and leaving it keeps the cached wheel valid.

## 8. The form factor, injected before the first script · _v0.73.0 (MainActivity.formFactor, platformScript, reform, devices)

The family contract is `window.__FORM_PLATFORM__ = {os: "android", form}` at document start, limited to the engine's origin like the window key. Desktop means at least 1024 dp wide and a real (not virtual) mouse or touchpad among the input devices, so a DeX or Chromebook window with a pointer gets the desktop layout and the same width on a bare tablet does not; tablet is 600 dp and up; the rest is phone. `screenWidthDp` is the window's width, not the screen's, so a freeform window is measured as it is. A configuration change or an input device arriving or leaving recomputes it; when it changes, the start script is replaced (`ScriptHandler.remove` then add) so a reload gets the new value, and the live page gets it at once with a `form-platform` event, never a reload.

## 9. Agents through Termux · _v0.73.0 (Bridge.termuxState, termuxAllow, termuxCheck, termuxRun; Termux; AndroidManifest queries)

Command line agents cannot run inside the app, but Termux runs them, and Termux takes commands from other apps through `RunCommandService` when the app holds `com.termux.permission.RUN_COMMAND` and `allow-external-apps=true` is set. Package visibility on Android 11 and later needs the `queries` entry for `com.termux`, or `getPackageInfo` would say Termux is missing. The Termux side is the family's shared `Termux.kt`, copied from `/home/claude/sprint/shared/Termux.kt` with only its package line changed, so every Form app asks Termux the same way; keep it byte for byte apart from that line. Whether each agent really runs there is checked, not assumed: `Termux.probe` sends one background `RUN_COMMAND` running `command -v` for the four programs, and the stdout comes back through a mutable pending intent to a receiver registered for that one call (not exported; the pending intent carries the app's own identity). Termux's error for a refused command (allow-external-apps off) comes back the same way; no answer within 8 seconds counts as no answer, and the tab shows the second step. The bridge in `MainActivity` only translates: `termuxCheck` returns the programs Termux reported and the probe's note, `termuxRun` maps a program name to the shared list's id and calls `Termux.start`, so only the four known programs are ever run, never text from the page. Start runs the program in a foreground Termux session so the person sees it.

## 11. Other Form apps find the engine through a provider that answers only the same signer · _v0.73.0, logged 2026-12-15 (EngineProvider; Engine.whenReady publish, clear; formpdf_android.wait; AndroidManifest provider, queries)

kind: feat · logged: v0.73.0 · 2026-12-15

FormMCP, FormPortal and form.ext on the same device need the engine's address, window key and MCP path, and Android gives no shared folder to leave an `engine.json` in. `EngineProvider.kt` is the family's shared file, copied with only its package line changed: an exported provider at `[applicationId].engine` that checks the caller's signature itself and answers only an app signed with the same key (with debug keys it answers nothing, which is the intended failure). The first shared version used a custom signature permission declared by every app; two apps declaring the same permission with different keys cannot both install, so the permission is gone from the manifest. `Engine` publishes the row once the engine answers and calls `clear()` when the start fails; a second task on the engine's worker thread waits on the engine thread through `formpdf_android.wait()` and clears the row when the engine stops or exits unexpectedly, so the provider never answers for a dead engine. The launcher-intent query lets this app see the other Form apps' packages on Android 11 and later.

## 10. The print dialog counts the document's pages · _v0.73.0 (PdfPrintAdapter.pages, onLayout)

kind: fix · logged: v0.73.0 · 2026-12-15 · closes nodemode-dev/formPDF#30

The adapter said `PAGE_COUNT_UNKNOWN`, which leaves the print dialog to guess the count from the spooled file and shows an uncertain page range until it has. The print PDF is already laid out by the engine at the sheet size, so the adapter now opens it once with `PdfRenderer` and reports its real page count; if the file cannot be read it falls back to unknown as before. The file itself is still written whole and reported as all pages, which Android accepts and selects from.

## 12. One intake per open, reported save failures, names in any script · _v0.74.2, logged 2026-12-25 (MainActivity saver, onCreate, start, onSaveInstanceState, onStart; Engine.whenReady; Files.fit, bringIn)

kind: fix · logged: v0.74.2 · 2026-12-25

An opened file could be imported twice, a failed save said nothing and a failed start was not retried. A failed save now deletes the chosen document and shows a message; the staged copy is deleted only after a good save. File names keep letters, marks and digits of every script, with a byte limit and a guard for reserved names.
