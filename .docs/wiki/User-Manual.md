# User Manual

This manual is for the person using FormPDF. FormPDF reads, edits and converts PDFs on your own computer or device: view, comment, fill, sign, redact, organize, convert, check accessibility and print. An engine on your computer keeps every PDF as working copies, so the window, outside agents and the command line all work on the same documents, and nothing leaves the computer.

The repository's own manual is `docs/MANUAL.md`; Help, formpdf Help (F1) in the app has the short version and Help, Keyboard shortcuts (Mod+/) lists every key. These wiki pages follow `docs/MANUAL.md` and bring it up to v0.73.1 where the code has moved on (the AI providers, the agent dock's new tabs, Grok Build, the own titlebar and Android). In these pages Mod is Cmd on macOS and Ctrl on Windows, Linux and Android, and Alt is Option on macOS.

## The window

FormPDF has two faces. **Home** shows when no PDF is open: Open a PDF, Recent PDFs, Batch, Reviews, Create from pictures, Merge PDFs, Scan and the demos. **The workbench** opens over Home when a PDF is open:

| Part | What is in it |
| --- | --- |
| Title bar | the FormPDF mark (back to Home), the menus File, Edit, View, Tools, Extensions, Window and Help, the document name with an Edited badge, then Undo, Redo, Open, Print, Agents, Save and Close. On Windows and Linux also minimise, maximise and close |
| Tool row | the tabs (View, Comment, Fill Forms and Sign, Prepare form, Edit, Organize, Extract, Protect, Convert, Accessibility, Print, Assistant, Extensions) and the current tab's tools |
| Side bar | page thumbnails and bookmarks |
| Pages | the PDF |
| Panel | the current tab's options and lists |
| Status bar | page size and file size, progress, a hint, the agent's last change (with Undo turn), the page number, page display, zoom, Fit width, Fit page, Rotate view |

## The pages of this manual

| Page | What it covers |
| --- | --- |
| [[Manual-Home-and-Files]] | Home, opening, creating, scanning, saving, Batch, Reviews, picking up after a crash, the data folder |
| [[Manual-Workbench-Tabs]] | what each of the thirteen tabs does |
| [[Manual-Menus]] | every menu and item |
| [[Manual-Keyboard-Shortcuts]] | every key, and the Mod+K search |
| [[Manual-Preferences]] | every page of Preferences, and the 26 languages |
| [[Manual-Agents-and-Assistant]] | the Assistant, the agent dock, outside agents and Agent access, and `./formpdf run` |
| [[Manual-Extensions-and-Plugins]] | action lists, plug-ins and extensions |
| [[Manual-Android]] | FormPDF on an Android tablet or phone |

## Common tasks

### Fill and sign a form

1. Open the PDF (Mod+O). Choose the **Fill Forms and Sign** tab.
2. Fill the fields, then **Apply to form** (tick flatten if the fields should become page content).
3. Draw or type a signature and place it, or sign with a digital ID into an empty signature field.
4. Save (Mod+S).

### Black out private information

1. Open the **Protect** tab. Under Find text to redact choose words, a phrase, email addresses, phone numbers or another preset, and tick the matches.
2. Mark them, or draw boxes over areas, then **Apply redactions**. What is under each box is removed for good.
3. Optionally **Find hidden information** and **Remove ticked**, then Save.

### Turn a scan into searchable text

1. Open the **Convert** tab, choose **Make searchable (OCR)**, the resolution and the pages, and run it. About ten seconds a page.

### Combine files into one PDF

1. On Home choose **Merge PDFs**, or File, Combine files into a PDF.... Add or drop PDFs, pictures and Office files, order them, and **Create PDF**. Office files need LibreOffice installed.

### Run one action on many PDFs

1. On Home open **Batch**, add the PDFs, choose the action and its options, and **Run on all files**. The results go into a new folder under Exports; your PDFs are not changed.

### Print a booklet

1. Mod+P opens the **Print** tab. Choose Booklet, the binding edge and the paper, check the preview, and Print.

## Desktop differences

- **macOS:** the menus are always in the menu bar at the top of the screen.
- **Windows and Linux:** FormPDF draws its own titlebar with the menus, the document's title and the window buttons, and resizes from every edge. On Linux, View, Use the desktop's titlebar brings the desktop's frame back.
- **In a browser:** Save downloads the file; the desktop app asks for a path, by default the Exports folder.
- **Android:** see [[Manual-Android]].

The developer pages start at [[Home]].
