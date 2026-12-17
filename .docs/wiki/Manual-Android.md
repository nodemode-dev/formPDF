# FormPDF on Android

FormPDF for Android (since v0.72.0) is the same window and the same engine as the desktop app, inside one app, so PDFs never leave the device. It needs Android 14 or later on a 64-bit Arm device: Arm tablets and phones, Samsung DeX and Arm Chromebooks (Intel and AMD Chromebooks are not covered yet). Get `formpdf-0.73.1-android-arm64.apk` from https://formai.tools/download/ or FormPortal, see [[Getting-Started]].

The Android app is in testing: it is built and released, but the developers have not run it on a physical device or an emulator. Please report what you find.

## The layout

| Device | Layout |
| --- | --- |
| A window at least 1024 dp wide with a mouse or touchpad (DeX, a Chromebook, a large screen) | the desktop layout |
| A tablet (600 dp or wider) | touch-sized controls |
| A phone | one column |

Every layout keeps the whole menu row, which scrolls sideways when narrow. Resizing a DeX or ChromeOS window, rotating a tablet or plugging in a keyboard reflows the window without reloading it.

## Opening, saving, sharing and printing

- **Open:** FormPDF is offered when you open a PDF from Files, Drive, a mail attachment or any other app, and Share to FormPDF opens one too. Open a PDF… inside the app uses Android's file picker.
- **Save and export:** every save and every export goes through Android's own save sheet, ACTION_CREATE_DOCUMENT: you choose the place (the device, an SD card or any cloud storage the device has) and the name. Save always asks, even for a file you opened from another app. Nothing is written outside the app's own storage without that sheet.
- **Share:** sends the file to another app.
- **Print:** uses Android's print system, so any printer or Save as PDF the device offers works. The print dialog shows the document's own page count.

## What works and what does not

| Works on Android (as the code is written; not tried on a device) | Stays on the desktop app |
| --- | --- |
| Every workbench tab: viewing, comments, forms and signing, editing, organizing, extracting, redaction and protection, conversion to Word, PowerPoint, HTML, RTF and Excel, accessibility, print layouts | Make searchable (OCR) |
| The Assistant with any provider from Preferences, AI | Combine files with Office files (needs LibreOffice) |
| Claude Code, Codex, OpenCode and Grok Build through Termux | terminals inside FormPDF, Cursor, Antigravity, and the MCP server for outside agents |

## Agents through Termux

The dock opens with **Providers** and **Termux agents**. Termux agents:

1. checks that Termux is installed;
2. asks for Termux's Run commands permission with an Allow button;
3. lists the agents Termux has (Claude Code, Codex, OpenCode, Grok Build), each with Start, which opens it in a new Termux session (not inside FormPDF);
4. when Termux does not answer, shows the line that sets `allow-external-apps=true` in the termux.properties file in the .termux folder of Termux's home.

Install the agents inside Termux first (for example `pkg install nodejs`, then `npm install -g @anthropic-ai/claude-code`). Ollama is reached by its address as a provider.

## Keys and other Form apps

AI keys are sealed with a key held by the Android Keystore. Other Form apps signed with the same key (FormMCP, FormPortal, form.ext) can find FormPDF's engine on the device.

Related: [[Android]] · [[Manual-Agents-and-Assistant]] · [[User-Manual]]
