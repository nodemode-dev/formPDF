# Desktop shell

The desktop shell is a Tauri 2 program in Rust. It shows a splash, starts the frozen engine as a sidecar, opens the window on the engine's address, and adds what a browser cannot: native save and open dialogs, the macOS menu bar, the own titlebar on Windows and Linux, the Linux AppImage's menu entry, the interface size before the first paint, and ending the engine with the app. The PDF work is all in the engine.

## Layout

| Path | What lives there |
| --- | --- |
| `src-tauri/src/main.rs` | the builder, plugins, the boot and the window |
| `src-tauri/src/engine_start.rs` | starting and waiting for the engine, failures and their dialog |
| `src-tauri/src/reveal.rs` | the splash and showing the window when it is ready |
| `src-tauri/src/titlebar.rs`, with the window's `frontend/src/ui/caption-buttons.ts` | the own titlebar on Windows and Linux, and Linux's "Use the desktop's titlebar" |
| `src-tauri/src/traffic_lights.rs` | the macOS window buttons |
| `src-tauri/src/ui_scale.rs` | the interface size, applied before the window paints |
| `src-tauri/src/desktop_entry.rs` | the Linux AppImage's applications-menu entry |
| `src-tauri/src/system_wayland.rs` | the system Wayland library on Linux, when it fits |
| `src-tauri/src/text_edit.rs` | the Edit menu's text commands for the native menu |
| `src-tauri/src/win_job.rs` | the Windows job object that ends the engine with the app |
| `src-tauri/tauri.conf.json` | name, version (the one formcompiler and the Android build read), identifier, windows, the sidecar, bundle |
| `src-tauri/capabilities/`, `src-tauri/build.rs` | the window's permissions and app commands |
| `src-tauri/entitlements.plist` | hardened-runtime exceptions for the frozen engine on macOS |
| `src-tauri/windows/` | the Windows installer pieces |
| `setup/freeze_backend`, `setup/desktop_build`, `setup/desktop_dev`, `build_app` | freezing the engine with PyInstaller, the desktop build, the desktop window from source, and the one-step build |

## How it works

`./build_app` (or `./formpdf desktop build`) builds the window, freezes the engine with PyInstaller into the sidecar folder, and runs `tauri build`. At start the shell shows the splash, starts the sidecar, waits for its address, and loads the window from it. Save asks for a path with a native dialog, by default the Exports folder of the data folder.

On macOS the menus are always in the menu bar at the top of the screen (since v0.73.0 there is no "Menus in Window" option). On Windows and Linux the window draws its own titlebar with the menus, the document's title and the window buttons, and resizes from every edge.

## The contract

1. The shell holds no state; it starts, shows and stops. New behaviour belongs in the engine or the window.
2. A new app command is added to `src-tauri/build.rs` and the capability file as well as to the code.
3. The engine always ends with the app, on every system.

## Gotchas

- The desktop app on macOS, Windows and Linux was not run by hand in the 0.73.0 check (`BUILD_NOTES.md`); formcompiler builds and signs the releases.
- On macOS the frozen engine needs `src-tauri/entitlements.plist` to load the libraries it unpacks.

## Related

[[Architecture]] · [[Releasing]] · [[Getting-Started]]
