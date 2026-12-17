# Getting Started

There are three ways to get FormPDF: install the desktop app formcompiler builds, install the Android app from the same release, or run it from a clone of this repository. The last is the way to develop it.

## Install the released app

The current release is v0.73.1. Download it from https://formai.tools/download/ (the download index picks the file for your computer) or install it with FormPortal. Each release carries:

| System | Files |
| --- | --- |
| macOS | dmg for Apple silicon (arm64) and for Intel (x64) |
| Windows x64 | setup.exe (NSIS), msi, and a portable zip |
| Linux x64 | AppImage, deb and rpm |
| Android 14 or later, arm64 | `formpdf-0.73.1-android-arm64.apk` |

The APK installs on 64-bit Arm devices with Android 14 or later (Arm tablets and phones, Samsung DeX, Arm Chromebooks; Intel and AMD Chromebooks are not covered). Download it on the device and allow the browser or file manager to install it when Android asks. It has not been run on a physical device by the developers; see [[Manual-Android]] and [[Android]].

## Run from source

You need Python 3.12 or later and Node 20.19, or 22.12 or later. The desktop app also needs Rust and, on Linux, the WebKitGTK 4.1 development files.

```sh
git clone git@github.com:nodemode-dev/formpdf.git
cd formpdf
./formpdf install      # the engine's venv and the window's packages
./formpdf              # engine on 127.0.0.1:8198, window on http://localhost:5198
./formpdf doctor       # toolchain, venv, packages and whether 5198 and 8198 are free
```

`formpdf_oc_install` (or `formpdf_oc_install.bat`) does the install in one step.

| System | Install | Run in development | Desktop window from source | Build the desktop app |
| --- | --- | --- | --- | --- |
| macOS and Linux | `./formpdf install` | `./formpdf` | `./formpdf desktop dev` | `./build_app` (or `./formpdf desktop build`) |
| Windows | `formpdf.bat install` | `formpdf.bat` | `formpdf.bat desktop dev` | `build_app.bat` |
| Android (APK) | | | | `setup/build_android 0.73.1`, see [[Android]] |

## The root command

`./formpdf` (`formpdf.bat` on Windows) calls the scripts in `setup/`:

| Command | What it does |
| --- | --- |
| `boot` (or nothing) | the engine on 8198 and the window on 5198 together |
| `install`, `install-desktop` | the engine and window packages; PyInstaller and the Rust and Tauri checks |
| `backend`, `frontend` | one half only |
| `build`, `serve` | build the window, then serve it from the engine on 127.0.0.1:8198 |
| `freeze` | freeze the engine into the Tauri sidecar |
| `desktop dev`, `desktop build`, `build-app` | run or bundle the desktop app |
| `doctor` | check the toolchain, installs and ports |
| `mcp` | the MCP server on stdio, for Claude Desktop and other stdio clients |
| `agents install`, `agents sync` | set up the agent programs; refresh the skills and `agents/manifest.json` (`sync --check` only checks) |
| `run <action> [args]` | a PDF job without the window; `./formpdf run actions` lists them |
| `cli list`, `cli describe`, `cli run` | the window's commands, run in the open window |
| `claude [args]` | Claude Code in this terminal with FormPDF's tools attached |
| `clean [--all]` | remove build output (`--all` also the venv and node_modules) |

Optional parts: `./formpdf install` also installs the OCR engine for Make searchable (`backend/requirements_ocr.txt`, about 150 MB) unless `FORMPDF_NO_OCR=1` is set first, and LibreOffice (installed separately, from libreoffice.org) converts Office files in Combine files.

## Environment

`FORMPDF_PORT` moves the engine off 8198 and `FORMPDF_DATA_DIR` moves the data off `~/Formpdf`. The data folder is described in [[Manual-Home-and-Files]].

Next: [[Architecture]] for how the parts fit, or [[User-Manual]] to use the app.
