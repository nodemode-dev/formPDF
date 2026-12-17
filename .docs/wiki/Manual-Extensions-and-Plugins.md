# Action lists, plug-ins and extensions

FormPDF grows in three ways: action lists (your own sequences of actions), plug-ins (folders of code in the data folder) and extensions (sandboxed add-ons shared by the Form family). The sections "Action lists and plug-ins" and "Extensions" of `docs/MANUAL.md`, and `docs/EXTENSIONS.md`, have the details.

## Action lists

Tools, Action lists… runs a sequence of actions on the open PDF as one change you can undo. Five come with FormPDF:

| List | What it does |
| --- | --- |
| Prepare for distribution | removes metadata, scripts, attached files, private data and thumbnails, then compresses |
| Optimise scans | makes scanned pages searchable, straightens them, compresses |
| Mark confidential | a watermark and a confidential footer with page numbers |
| Make accessible | tags the PDF and applies every accessibility fix that needs no person |
| Archive as PDF/A | converts to PDF/A |

To make your own: Tools, Record an action list, make the changes in any tab, then **Stop and save** in the bar at the top and name it (Cancel throws it away). Saved lists run from Home, Batch (Run an action list) over many files, from agents, and from the command line (`./formpdf run run_list report.pdf --set list="Mark confidential"`).

## Plug-ins

A plug-in is a folder in the plugins folder of the data folder (`~/Formpdf/plugins`) with a plugin.json, an engine file in Python and a window file in JavaScript. `docs/plugins/word-count` is a sample to copy there. Nothing in a plug-in runs until you turn it on in Preferences, Plugins, Plug-ins, and a plug-in turns itself off again if any of its files change. A plug-in runs with the same access to your files as FormPDF, so turn on only plug-ins you trust. Its actions appear in the Mod+K search, in Batch, in action lists and for agents.

## Extensions

Extensions are web pages FormPDF shows in a sandbox. FormPortal installs them, form.ext makes them, and formai.tools lists them. An extension reaches FormPDF only through the calls `docs/EXTENSIONS.md` lists, and only after you allow what it asks for.

- **Extensions menu:** one item per command extensions add (Name: Title), then Extensions Panel, Reload Extensions and Manage in FormPortal.
- **Extensions tab:** every extension found, with its version, where it came from, the permissions it asks for, and its state (Ready, Needs Permission, or Refused with the reason). **Open** shows its panel.
- **Permissions:** the first time an extension version runs, FormPDF lists what it asks for (read and change the open document, open files you choose, save files where you choose) and you choose **Allow** or **Not Now**. Allow is remembered for that version.
- **Undo:** everything an extension changes in one go is one change in Edit, Undo.
- **Agents:** `extensions_list` and `extension_command` run the same commands, with the same permission dialog.

## Forms with calculations

Forms with the standard AcroForm calculations, formats, keystroke limits and range checks work as you fill them. FormPDF never runs a form's own JavaScript; a form with custom scripts says how many it skipped. Preferences, File Handling, Forms turns calculations off.

Related: [[Manual-Workbench-Tabs]] · [[Manual-Preferences]] · [[User-Manual]]
