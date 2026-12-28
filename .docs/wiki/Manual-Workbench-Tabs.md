# The workbench tabs

The workbench has fourteen tabs in its tool row, also in the Tools menu. Each tab shows its tools in the row and its options in the panel at the right. The full description of every tool is the tab table in `docs/MANUAL.md`; this page says what each tab is for and the main things in it.

| Tab | What it is for |
| --- | --- |
| View | reading: Select and Hand, Find in document (Mod+F), the document's properties; page display (single, continuous, two-page, cover page); Reading mode (one readable column, text size with Mod and plus or minus, Esc to go back); Read aloud with voice and speed; Compare with another PDF (insertions green, changes amber, deletions red, pictures purple) |
| Comment | highlight, underline, strike through, sticky notes, text boxes, freehand, shapes, lines and arrows; replies and status (Accepted, Rejected, Completed); Apply to PDF writes real annotations or flattens them. Measure distance, perimeter and area. Check spelling (F7). Export and import comments as XFDF; export text changes as JSON for the InDesign script in `docs/indesign/` |
| Fill Forms and Sign | fill fields and Apply to form; add text; draw or type a signature; sign with a digital ID (make one or import .p12 or .pfx), certify, lock fields, add a timestamp; the Signatures list says whether each signature is valid and what changed after it; Request signatures; twelve business stamps, dynamic stamps, sign-here tags and stamps from a picture |
| Prepare form | draw text, multi-line, check box, radio, dropdown, list box, date and signature fields; set name, tooltip, default, options, format, required and read-only; align and space fields; Apply to PDF |
| Edit | header and footer with Page, Pages, Date, File and Bates tokens; crop pages; page numbers; watermark; links; attached files; Add text, Add picture and Select (move, resize, rotate, crop, replace, order and align any text or picture on the page, including what the PDF already had); citations and a bibliography from FormCite |
| Organize | rotate, delete and reorder pages by dragging, insert blank pages or pages from another PDF, extract pages, Apply changes; split by ranges such as `1-3, 4-6, 7-`; merge PDFs |
| Extract | text (copy, .txt or .md), pictures, and tables (CSV or .xlsx) from this page, all pages or a range |
| Protect | password and permissions (AES-256), remove a password; find and redact text by words or presets (email, phone, card numbers, dates, regular expression), mark areas, Apply redactions; edit metadata; Find hidden information and Remove ticked |
| Convert | Make searchable (OCR, on this computer, 200 to 400 dpi); Export to PowerPoint (editable text, shapes and pictures where it can); Save as Word (.docx), HTML, RTF or Excel; Compress; export pages as PNG |
| Accessibility | Run check against 32 PDF/UA and WCAG rules, Fix and Fix what can be fixed, Report; Tag the PDF; reading order; alternate text for figures |
| Print | Pages, Booklet or Poster layouts, pages per sheet, size, paper, orientation, comments and fields, Grayscale; Save print PDF; PDF/A check and convert, PDF/X-4 with an ICC profile; Preflight with fixups and a report |
| Translate | the PDF as sentences beside its pages, with a translation memory, terms, checks and a model on this computer; XLIFF, TMX and TBX in and out; Build translated copy makes a new PDF in the same layout and lists what to look at |
| Assistant | uses the AI provider set in Preferences, AI (off until you choose one): Ask this PDF with page citations, Summarise, Generate a presentation, Generate a picture (needs OpenAI or a picture server on your computer) |
| Extensions | every extension FormPDF found, its permissions and state, and its panel; see [[Manual-Extensions-and-Plugins]] |

## Find a command or tool

Mod+K (also Help, Find a command or tool…) searches every command and tool in your own words, such as "bates", "black out", "powerpoint" or "bulk". Commands that cannot run now stay in the list, dimmed, with the reason. Up and Down move, Enter runs, Esc closes; the commands you use most rise to the top.

## Workspaces

The Window menu starts with the workspaces, each a set of tabs and a panel layout: All tools, Read, Review, Prepress, Forms and Accessibility, plus any you saved. **Save workspace as…**, **Reset this workspace** and **Delete this workspace** (your own only) follow, then the layout switches **Page list**, **Panel**, **Comments under the page list** and **Labels on toolbar buttons**, and the submenus **Panel position** (Right, Left, Bottom, Floating) and **Page list position** (Left, Right).

## What works on Android

Every tab works on Android except what needs a program Android does not have: Make searchable (OCR) and Office files in Combine files show as not available there, and Translate has no machine translation. Print uses Android's print system. See [[Manual-Android]].

Related: [[User-Manual]] · [[Manual-Menus]] · [[Manual-Keyboard-Shortcuts]]
