# PDF library

`backend/app/services/pdf/` is where FormPDF does PDF work: one module per kind of job, and one action registry that the window, Batch, action lists, the MCP `pdf` tool and the headless CLI all read. It is built on pypdf, pypdfium2 (rendering), pdfplumber (layout and text), reportlab (drawing new content), fonttools, pyHanko (digital signatures), python-docx, python-pptx and openpyxl (exports), and RapidOCR on ONNX Runtime for OCR (`backend/requirements_ocr.txt`).

## Layout

| Path | What lives there |
| --- | --- |
| `backend/app/services/pdf/actions.py` | the action registry: each `Action` has a name, a kind (read, change or export), a label, search words, fields and its function; `describe()` is what agents and Batch see |
| `backend/app/services/pdf/docs.py`, `core.py` | the versions of each document, opening, passwords |
| `backend/app/services/pdf/edit.py`, `textedit.py`, `items.py`, `objects.py`, `boxes.py`, `paths.py` | header and footer, Bates, crop, page numbers, watermark; editing text and pictures already on the page |
| `backend/app/services/pdf/content/` | the content stream reader and writer: `fonts.py`, `interp.py`, `streams.py` |
| `backend/app/services/pdf/redact.py`, `search.py`, `sanitize.py` | find and redact (true removal), hidden information |
| `backend/app/services/pdf/annot.py`, `xfdf.py`, `measure.py`, `spell.py` | comments and replies, XFDF import and export, measurements, spelling |
| `backend/app/services/pdf/forms.py`, `sign.py` | form fields and filling; digital IDs, signing, certifying, validation |
| `backend/app/services/pdf/layout.py`, `word.py`, `slides.py`, `exports.py`, `compose.py`, `create.py` | reading order and reflow, Word, PowerPoint, HTML, RTF and Excel, creating and merging |
| `backend/app/services/pdf/ocr.py` | Make searchable, straightening scans |
| `backend/app/services/pdf/access.py`, `outline.py`, `contrast.py` | the 32-rule accessibility check, tagging, reading order, alternate text, bookmarks |
| `backend/app/services/pdf/printing.py`, `pdfa.py`, `pdfx.py`, `preflight.py`, `verapdf.py`, `separations.py`, `colour.py` | print layouts, PDF/A, PDF/X-4, preflight and fixups |
| `backend/app/services/pdf/compare.py`, `links.py`, `attach.py`, `changes.py` | compare, links, attached files, text change lists |

## How it works

Each module exposes functions that take a source path and arguments and write a result path. `actions.py` registers them as actions; `backend/app/routers/pdf.py` runs a changing action through `_derive`, which makes a new version and keeps the password of a protected PDF. A read action returns data (text, tables, find results, the accessibility report) without a new version. Batch and action lists run the same actions over many files or in sequence, and plug-ins add actions with `owner` set to the plug-in.

Redaction is true removal: the text, pictures, shapes, comments and fields under each box are taken out while the rest of the page stays selectable text; with Scanned pages ticked, the marked pages become pictures instead. Comments and form filling on a signed PDF are written as an incremental update so signatures stay valid.

## The contract

1. A new action is registered once in `actions.py` with its kind, label, words and fields; it then appears in the window's search, Batch, action lists, MCP and `./formpdf run` without more code.
2. A changing action writes a new file and never touches its input.
3. Redaction must remove what is under the box, never only cover it; a test in `backend/tests/test_redaction.py` holds this.
4. Nothing in the library runs a PDF's own scripts or fetches anything over the network.
5. The reasoning for each module is in `backend/HASHOUT_LOG.md`.

## Gotchas

- Export to PowerPoint keeps what it cannot rebuild (shadings, soft masks, clipped shapes) in a picture behind the slide, so a slide can look right but not be fully editable.
- Fonts a PDF lacks are embedded from Liberation when converting to PDF/A; PowerPoint substitutes fonts it does not have.
- pypdfium2 has no x86_64 Android build, which is why the APK is arm64 only.

## Related

[[Engine]] · [[Manual-Workbench-Tabs]]
