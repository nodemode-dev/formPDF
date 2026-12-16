# File maps

## Engine (backend/)

| Path | Role |
| --- | --- |
| `app/main.py` | FastAPI app, CORS, discovery file `~/Formpdf/engine.json` (port, pid), routers, static `FORMPDF_DIST` |
| `app/core/config.py` | ports (5198, 8198), `FORMPDF_*` env, data folders (Pdf, Media, Exports), settings.json |
| `app/core/ids.py` | short ids, picture ids by content hash |
| `app/routers/pdf.py` | `/api/pdf/*`: open, open-path, recent, forget, merge, write, create, and per document file, info, text, images, tables(.xlsx), fields, annotate, organize, split, protect, unlock, redact, metadata, compress, page-numbers, watermark, header-footer, crop, find, comments, render, pages.zip, pptx, sheet, reflow, docx, hidden, sanitize, form, compare, save |
| `app/routers/live.py` | `/api/live` WebSocket: windows say hello, report their open document, answer window tools |
| `app/routers/mcp.py` | `/mcp` MCP server: 15 tools, the guide resource, the pdf-job prompt, consent, turns, live landing of agent versions |
| `app/routers/system.py`, `media.py` | health, version, capabilities, settings; extracted pictures |
| `app/routers/batch.py` | `/api/batch`: upload copies, run one action on many files as a job, status, zip of results |
| `app/services/bridge.py` | window list, the window's open document, `window_call` |
| `app/services/session.py` | `~/Formpdf/session.json`: the window's open document, for Home's pick-up and recovery line |
| `app/services/pdf/actions.py` | the pdf action registry: kinds, labels, suffixes, synonyms, batch fields, `run` handlers |
| `app/services/pdf/content/` | content interpreter (`walk`: glyphs and draws tied to operators), `FontInfo`, `write_page`, `replace_form` |
| `app/services/pdf/fontkit.py`, `app/fonts/` | Inter, Noto Serif, JetBrains Mono embedded as subsets; `covers`, `pick` |
| `app/services/media.py` | formpdf-owned picture store for extracted images (replaces formsld's media service) |
| `app/services/pdf/docs.py` | working copies `Pdf/pdf_xxxxxxxxxx.pdf` with meta (name, path, root key, protect), `derive`, recents (24) |
| `app/services/pdf/core.py` | info, text, images, tables, merge, split, render, pages zip, the `PDFIUM` lock (`serial`) |
| `app/services/pdf/edit.py` | organize, fields, protect, unlock, redact, metadata, compress, page numbers, watermark, header and footer, crop |
| `app/services/pdf/annot.py` | comments with replies and status, stamps, signatures, reading existing comments |
| `app/services/pdf/forms.py` | Prepare form: create, rename, delete fields |
| `app/services/pdf/layout.py` | reading order (XY cut), paragraphs, headings, runs; reflow for reading mode |
| `app/services/pdf/word.py` | PDF to Word (columns as Word sections, lists, running heads into header and footer) |
| `app/services/pdf/exports.py` | the shared reading of a PDF for export (`document`: blocks, running lines removed, list groups) and `to_html`, `to_rtf`, `to_xlsx` |
| `app/services/pdf/links.py`, `attach.py`, `measure.py`, `frame.py` | links (`links`, `edit_links`), attached and pinned files (`attachments`, `edit_attachments`), measurements (`measure`, `measurements`, `snap_points`), top-left page frame to PDF space |
| `app/services/pdf/items.py` | page items: added text (own layout over the font kit) and pictures (native encoding) as tagged forms with one placing stream each, existing pictures converted in place, crop, rotation, flips, z-order, comment order (`items`, `edit_items`), render without an item |
| `app/services/pdf/redact.py` | true redaction over the content interpreter: glyphs, covered pixels, shapes, comments, fields and item text removed, forms copied on write, clip-out, re-read and render checks, overlay; `mark_redactions` |
| `app/services/pdf/textedit.py` | text already on a page: paragraph detection (runs, lines, table walls, duplicate and invisible layers, alignment, bullets), conversion of paragraphs into page items in one pass with the document's font reused where it can encode the text |
| `app/services/pdf/ocr.py` | text recognition with RapidOCR on onnxruntime: status and model lookup (Formpdf/models/ocr, then the package), render capped at the scan's resolution, straightening, invisible per-word text layer tagged `/FormpdfOCR`, rotated pages (`ocr`) |
| `app/services/scan.py`, `app/routers/scan.py` | scanners: mDNS browse and eSCL client for network scanners, SANE and WIA for connected ones; `/api/scan/devices`, `/capabilities`, `/run` (new PDF or added to the open one, optional OCR) |
| `app/services/pdf/sign.py`, `app/routers/identity.py` | digital signatures with pyHanko: digital IDs and trusted certificates in the data folder, `sign` (field or box, appearance, certify, lock, timestamp), `signatures` (verdicts and formpdf's own change analysis), `request_signatures`, joining signed copies, signed revisions; `/api/identities`, `/api/trust`, `/api/pdf/{id}/request/join`, `/api/pdf/{id}/signatures/{n}/revision` |
| `core.writer`, `core.keep_pages` | incremental saves for signed PDFs, used by annotate and fill so signatures stay valid |
| `app/services/pdf/access.py` | accessibility: `autotag` (layout blocks to a structure tree, marked content written stream by stream), `accessibility` (32 PDF/UA and WCAG checks), `fix_accessibility`, `structure` and `edit_structure` (regions, alternate text, reading order, decorative), `accessibility_report` (HTML) |
| `app/services/pdf/printing.py`, `colour.py` | print imposition (`print_layout` plan, `print_pdf`: pages per sheet, booklet, poster) and colour conversion to gray or RGB, also used to scan which colour spaces a file uses |
| `app/services/pdf/pdfa.py`, `preflight.py`, `app/fonts/Liberation*` | PDF/A check and convert (2b, 2u, 3b), PDF/X-4 with a supplied profile, font embedding from Liberation; preflight profiles, fixups and report |
| `app/services/lists.py`, `plugins.py`, `app/routers/lists.py` | action lists (`run_list`, built-in and saved lists in `data/actions`) and plug-ins (`data/plugins/[id]`, consent by hash, `api.action` registers ordinary actions); sample in `docs/plugins/word-count` |
| `app/services/pdf/spell.py`, `app/dict/` | Hunspell-format dictionary reader, `spell` and `spell_fix`; SCOWL en_US with its notices, more languages in `~/Formpdf/dictionaries` |
| `app/services/pdf/slides.py`, `objects.py` | PDF to PowerPoint (`to_pptx`) and contact sheets (`contact_sheet`); `objects.split` walks pdfium's page objects to take out text, rebuildable paths and pictures and turned text before the slide picture is rendered |
| `app/services/ai.py`, `app/routers/ai.py` | AI tools: provider settings (keys in `providers.py`: the system keychain, or a sealed file), chat and picture calls to Anthropic, OpenAI or a local server, page-cited grounding with quotation checks, `ai_ask`, `ai_summary`, `ai_outline`, `ai_deck`, `ai_picture`, and questions waiting for the agent (`answer_question` in `mcp.py`) |
| `app/services/office.py` | finds the person's LibreOffice and converts Office files headless (macros and link updates off), used by `create.from_files`, `open_pdf` and `merge` |
| `app/services/pdf/xfdf.py`, `app/services/reviews.py`, `app/routers/reviews.py` | `export_xfdf` and `import_xfdf`; the review summary behind Home > Reviews (`/api/reviews`) |
| `app/services/pdf/sanitize.py`, `search.py`, `create.py`, `compare.py` | hidden information, find (presets, regex), PDF from pictures and files, compare |
| `formpdf_engine.py` | frozen entry: `--selfcheck`, free port, bundled dist |

## Window (frontend/src/)

| Path | Role |
| --- | --- |
| `main.ts`, `app.ts` | composition root: Home, the workbench, live client, agent bridge, dialogs, global keys |
| `ui/home.ts` | Home: open, open by path, recent PDFs with forget, create from pictures, merge, agents, preferences |
| `ui/app-dialogs.ts` | Preferences (with the Network list), Agents, Help, Keyboard shortcuts |
| `ui/palette.ts`, `ui/batch.ts`, `ui/reviews.ts`, `ui/resume.ts` | Mod+K palette, Home > Batch, Home > Reviews, Home's pick-up and recovery line |
| `pdf/tools.ts` | tool registry: sections, commands and synonyms that tools add to the workbench; page tools (`useTool`) and per-page layers (`page`) |
| `tools/` | registered tools: `links.ts`, `attachments.ts`, `content.ts` with `richtext.ts` (Edit), `measure.ts`, `spell.ts` (Comment), `exports.ts` (Convert), `formalign.ts` (Prepare form), `certsign.ts` (Fill Forms and Sign: digital IDs, certificate signing, signature list, signing requests), `access.ts` (the Accessibility tab: check, tags, reading order, alternate text), `print.ts` with `pdf/printjob.ts` (the Print tab: layout and preview, PDF/A and PDF/X, preflight; printing a print PDF), `lists.ts` with `pdf/recorder.ts` (Tools > Action lists and recording), `xfdf.ts` (Comment: Share comments), `assistant.ts` (the Assistant tab: ask, summarise, presentation, picture), `overlay.ts` page layers, imported by `tools/index.ts`; `pdf/align.ts` is the shared align and distribute math |
| `ui/dom.ts`, `icons.ts`, `menu.ts`, `commands.ts`, `dialogs.ts`, `dropdown.ts`, `toast.ts`, `themes.ts`, `brand.ts` | the form family toolkit and the formpdf mark |
| `live/socket.ts`, `live/agent.ts` | WebSocket client, window tools (consent, state, open, commit, undo-turn, saved) |
| `pdf/workbench.ts` | the workbench shell, menus, history of versions with agent turns, save, print, close guard |
| `pdf/panels.ts` | side panes for every tab |
| `pdf/viewer.ts` | pdf.js viewer, layouts, zoom, thumbnails in fixed slots |
| `pdf/annotate.ts`, `stamps.ts`, `fill.ts`, `form.ts`, `organize.ts`, `compare.ts`, `create.ts`, `find.ts`, `reading.ts`, `api.ts` | tools per tab and the REST client; `pdf/formcalc.ts` runs standard form calculations, formats, keystrokes and range checks for `fill.ts`; `pdf/plugins.ts` loads plug-in actions and window files |
| `styles/` | tokens, shell, panels, dialogs, app-dialogs, pdf, light mode, scrollbars, fonts |

## Desktop and setup

| Path | Role |
| --- | --- |
| `src-tauri/src/main.rs` | spawns the sidecar, waits for its port, opens the window; opens `.pdf` files (arguments, single instance, macOS open events) |
| `src-tauri/tauri.conf.json`, `capabilities/default.json` | product formpdf, identifier `ai.nodemode.formpdf`, `.pdf` association, permissions |
| `setup/` | install, boot, build, serve, freeze, desktop, doctor, clean, run (CLI), mcp_stdio, agents (with `.bat` twins) |
