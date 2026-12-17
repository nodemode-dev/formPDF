# Home, files and saving

Home opens when no PDF is open, and from the FormPDF mark in the workbench title bar, File, Home (Alt+Mod+H) or Close PDF. The sections "Home", "The workbench" and "The data folder" of `docs/MANUAL.md` say the same at more length.

## Home

| Part | What it does |
| --- | --- |
| Start | **Open a PDF**: drop a PDF on the window or choose Open PDF (Mod+O). Dropping pictures or several PDFs starts Create PDF instead. **Open by path** takes a full path. **Create from pictures**, **Merge PDFs**, **Scan** and **Use your agent** (the Agents dialog) |
| Demos | three sample PDFs that open as new unsaved copies: Pages and search (an illustrated Alice in Wonderland), Annotate, fill and sign (a half-filled loan form), and Redact, compare, convert (a season report with contacts and hidden data). Also in the Help menu |
| Recent PDFs | the PDFs you opened, newest first; click to open the version you last had, the x forgets it (the file is not touched) |
| Batch | one action on many PDFs: page numbers, header and footer with Bates numbers, watermark, crop, redact, protect, metadata, compress, remove hidden information, link addresses, split, Word, PowerPoint, HTML, RTF, Excel, or an action list. **Run on all files** puts each result in a new Exports folder; **Download all** gives a zip |
| Reviews | every recent PDF with comments: counts, who commented, open and resolved threads, last activity. Click to open it on the Comment tab |
| Picking up again | after a crash or a reload with unsaved changes, the line under the greeting offers to reopen them with the Edited badge on. Comments, field values and page moves not yet applied are not recovered |

## Opening and creating

- **Open a PDF…** (Mod+O), **Open from NetDocuments…** (once NetDocuments is set up, see `docs/CONNECT.md`).
- **Create PDF from pictures…** and **Combine files into a PDF…**: add or drop pictures, PDFs and Office files, order them, choose Fit to picture, A4 or Letter, margins and orientation, then **Create PDF**. Office files are converted by LibreOffice, which FormPDF uses but does not include; it runs with macros off.
- **Scan…**: network scanners that speak AirScan or eSCL, and connected ones through SANE on Linux and WIA on Windows. Glass or feeder, both sides, resolution, colour, Make the scan searchable, and with a PDF open, add the pages to its end.
- A password-protected PDF asks for its password and opens as an unlocked working copy.

## Saving

Changes build up as versions of the working copy: Undo and Redo step through them. **Save** (Mod+S) writes the PDF: in a browser it downloads, in the desktop app it asks for a path (by default the Exports folder). **Save As…** (Shift+Mod+S) always asks. **Save to NetDocuments…** and **Send for signature with DocuSign…** appear once those services are set up. Opening another PDF or closing offers to save first.

On Android, Save and every export go through Android's own save sheet (ACTION_CREATE_DOCUMENT), where you choose the place: the device, an SD card or a cloud drive. Save always asks, even for a file opened from another app. See [[Manual-Android]].

## The data folder

Everything lives in `~/Formpdf` (or `FORMPDF_DATA_DIR`); on Android, in the app's private storage.

| Item | What it is |
| --- | --- |
| Pdf | every opened, created or changed version, and the recent list |
| Media | pictures extracted from PDFs |
| Exports | files written by Save and by agents and exports without a path, and Batch results |
| Batch | copies of PDFs added to Batch in a browser, removed after a day |
| settings.json | preferences, including your spelling words |
| dictionaries, actions, plugins | extra Hunspell dictionaries, your action lists, plug-ins |
| office-profile | the LibreOffice settings FormPDF uses |
| session.json, engine.json | the PDF open in the window (for picking up again), and the running engine's port |

AI provider keys are kept in the system keychain, or in an encrypted file where there is none (sealed with the Android Keystore on Android). Keys saved by earlier versions move there on first use.

Related: [[User-Manual]] · [[Manual-Workbench-Tabs]]
