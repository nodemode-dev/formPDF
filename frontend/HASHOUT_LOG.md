# frontend HASHOUT_LOG

Living log for the formpdf window, _v0.1.0. The code carries almost no comments; the reasons live here, anchored by file and symbol. Entries 1 to 5 were carried across from formsld 0.5.1 (its frontend entries 15, 24, 28, 32 and 8) and renumbered; the rest record the extraction. Read the map and the TOC first.

## Org navi map

```
src/main.ts                 entry: startApp
src/app.ts                  composition root: Home, the workbench, live client, agent bridge, dialogs, global keys
src/pdf/                    workbench.ts (shell, menus, history, agent turns), panels.ts (panes), tools.ts (tool registry), viewer.ts, annotate.ts,
                            stamps.ts, fill.ts, form.ts, organize.ts, compare.ts, create.ts, find.ts, reading.ts, api.ts, intent.ts
src/live/                   socket.ts (LiveClient for /api/live), agent.ts (window tools, command tools and consent)
src/io/api.ts               REST helpers for settings and capabilities
src/io/events.ts            SSE client for /api/events (terminal.*, chat.*)
src/automation/catalogue.ts the command catalogue: list, describe, run with checks, mirror to the engine
src/ui/terminal-dock.ts     the agent dock: xterm tabs, Claude Code, Chat tab, ask line, resize
src/ui/chat-pane.ts         Chat tab: streaming answer, tool chips with page links, usage, hand-offs
src/ui/markdown.ts          streaming Markdown to DOM, never parses HTML
src/styles/dock.css         dock, chat and Markdown styles
src/ui/                     toolkit (dom, dialogs, menu, dropdown, commands, icons, themes, toast, palette), brand.ts, home.ts, app-dialogs.ts
src/styles/                 tokens.css (the only z-index source), shell, panels, dialogs, app-dialogs, palette, pdf, light-mode, scrollbars, fonts
```

## TOC

1. Opening files by path · app.ts openPaths, window.__formpdfOpen
2. PDF Edit tab, comment threads and find to redact · pdf/panels.ts
3. Zero shift on Home and in the workbench · ui/home.ts, styles/pdf.css
4. PDF page layouts, reading mode, forms, stamps and compare · pdf/viewer.ts and friends
5. Window tools and consent · live/agent.ts
6. What moved out of formsld and what was dropped · src/
7. Home is the front door; the workbench opens over it · app.ts, ui/home.ts
8. A menu bar in the workbench title · pdf/workbench.ts menus
9. Agent turns in the workbench history · pdf/workbench.ts agentCommit, undoAgent, state
10. Thumbnails in fixed slots and other shift fixes · pdf/viewer.ts Thumbs.sync, styles/pdf.css, pdf/panels.ts
11. Export to PowerPoint replaces PDF to deck · pdf/panels.ts, pdf/api.ts
12. The formpdf mark · ui/brand.ts
13. Command palette and the tool registry · ui/palette.ts, pdf/tools.ts
14. Batch on Home · ui/batch.ts
15. Resume on Home and the network list · ui/resume.ts, ui/app-dialogs.ts
16. Page tools and safe links · pdf/annotate.ts PageTool, pdf/tools.ts, tools/overlay.ts, pdf/workbench.ts openLink
17. The Links tool · tools/links.ts
18. The Attached files tool · tools/attachments.ts
19. Toasts and the comment list never move anything · ui/toast.ts, pdf/panels.ts
20. The Measure tool · tools/measure.ts
21. Web page, rich text and Excel · tools/exports.ts
22. Check spelling · tools/spell.ts
23. Text and pictures on the page · tools/content.ts, tools/richtext.ts
24. Redaction options and marks in the file · pdf/panels.ts Redact section
25. Selecting and editing text already on the page · tools/content.ts
26. Make searchable (OCR) · tools/ocr.ts
27. Scan · pdf/scan.ts, pdf/workbench.ts startScan, ui/home.ts
36. The agent dock · ui/terminal-dock.ts, ui/chat-pane.ts, ui/markdown.ts, io/events.ts, styles/dock.css, app.ts
37. The command catalogue · ui/commands.ts, automation/catalogue.ts, live/agent.ts, app.ts
38. Threading text boxes and the fonts dialog · tools/content.ts, styles/tools.css
39. Thread ports, move to page and Edit with · tools/content.ts paintBox, selectTool, moveToPage, mapFont; styles/tools.css .fs-cx-port
40. Existing shapes in Select · tools/content.ts shapes, editShapes, styleShapes; styles/tools.css .fs-cx-swatch
41. Page boxes and bleed, spot colour command · tools/boxes.ts, tools/index.ts, styles/tools.css .fs-bx; tools/content.ts tool-shape-spot
42. PDF/X version, check and PDF 2.0 in Print · tools/print.ts convertPdfx, checkPdfx, savePdf20, syncStd
43. Preflight as you work · tools/print.ts scheduleAuto, autoRun, flagBadge, fillCheck; styles/tools.css .fs-pdfwb-tab[data-flags]
44. Output preview · tools/output.ts layers, want, pump, loadInks, setHide; styles/tools.css .fs-sep-*
45. Workspaces · pdf/workspace.ts Workspaces; pdf/workbench.ts ws, wsMenu, Window menu; pdf/panels.ts wantComments, onThreads, comments; styles/pdf.css .fs-ws-*
46. Share comments: page range, status summary, text changes · tools/xfdf.ts said, importData, importXfdf, exportChanges
47. Alt text drafts and Tag correctness in Accessibility · tools/access.ts needsAlt, drafts, draftAlt, syncAlt, FIX_LABEL, CHECK_INTRO
48. Whiteout marks, redaction log and Undo redaction · pdf/panels.ts redLog, syncRedLog, redRow, redLogCsv; pdf/annotate.ts whiteout; pdf/api.ts Area.white, RedactEntry, Redacted
49. Large-file mode · pdf/viewer.ts large, previewUrl, previews, onScreen, loading, idleText, decorate, busy, Thumbs preview path; pdf/api.ts previewUrl; tools/print.ts auto pause
50. Interface languages · ui/i18n.ts, ui/i18n/langs.ts, ui/i18n/<code>.ts; app.ts start; ui/app-dialogs.ts Language picker; setup/i18n.py
51. Run-time messages by pattern · ui/i18n.ts plain, patternsFor, fromPattern, t; setup/i18n.py _templates, patterns; ui/app-dialogs.ts applyLang
97. The Form extension host · ext/extensions.ts, ext/host-bridge.ts (vendored), pdf/workbench.ts Extensions tab and menu
98. The three demos open inside the app · demos/catalog.ts, ui/home.ts, app.ts openDemo, pdf/workbench.ts openDemo, scripts/demo-media.py

## 1. Opening files by path · _v0.1.0 (app.ts openPaths, pdf/workbench.ts WorkbenchOptions.path)

The desktop shell passes files it was asked to open as repeated `?open=` parameters on the first load, and later through `window.__formpdfOpen(paths)`. PDFs go through `/api/pdf/open-path` into the workbench. The query is cleared with replaceState so a reload does not open the file again.

## 2. PDF Edit tab, comment threads and find to redact · _v0.1.0 (pdf/panels.ts syncAnnots, syncCrop, header and footer preview; pdf/annotate.ts crop tool)

Header and footer preview is a fixed-size miniature page whose six slots are patched as the fields change; tokens are inserted at the caret. The crop box is one overlay rectangle shared by typed margins and the drawn tool, kept in sync both ways by `syncCrop(source)`. Comment threads are keyed rows patched in place: replies and a status picked before Apply stay pending in the panel and are written with the comment. Find to redact lists matches with their context; Mark ticked adds the ticked matches to the marked areas, and Redact all matches sends every match and marked area to the engine at once.

## 3. Zero shift on Home and in the workbench · _v0.1.0 (ui/home.ts, styles/shell.css, pdf/panels.ts, styles/pdf.css)

The Recent PDFs row holds one skeleton card (same 4 by 3 preview as a real card) until the list arrives, and an empty card replaces it when there are none; cards get their name and meta when created because patchList only calls update on existing nodes. The workbench document name and status count have reserved boxes, the Document properties list keeps all fifteen rows and patches values, and the Edited badge toggles visibility so the centred title never moves.

## 4. PDF page layouts, reading mode, forms, stamps and compare · _v0.1.0 (pdf/viewer.ts setLayout, reading.ts, form.ts, stamps.ts, compare.ts, create.ts)

Paged layouts hide other pages with `.is-off` instead of removing nodes, so page virtualisation and canvas eviction keep working; two-up layouts are a CSS grid justified towards the gutter. Reading mode reserves each page section at the average height of the first chunk and compensates scrollTop for sections filled above the viewport. Read aloud speaks one sentence per utterance (Chrome cuts long ones) and highlights through the text-layer ranges Find uses. Stamps keep their aspect on resize; the window SVG and the engine's appearance stream share their geometry constants. Form drafts are applied by `flush`, so Save writes them; Compare is read-only and never flushes staged comments.

## 5. Window tools and consent · _v0.1.0 (live/agent.ts AgentBridge, Consent)

The engine asks the window over /api/live with `{t: "tool", name, args}` and waits for `toolResult`. Tools: consent (the Allow agents dialog, one question at a time however many agents ask), state, open, commit, undo-turn and saved. Allow turns agents on for good (Preferences and Agents can turn it off); Not now answers the agent at once.

## 6. What moved out of formsld and what was dropped · _v0.1.0 (src/)

Moved: `pdf/*` with the workbench and every tab, the ui toolkit (dom, icons, toast, dialogs, menu, commands, themes, dropdown), the styles the workbench and Home use (tokens, shell, panels, dialogs, app-dialogs, pdf, light-mode, scrollbars, fonts) and the pre-paint theme boot in index.html. Dropped: the deck engine, renderer, editor, presenter, automation and their styles, the deck dialogs, and every @fontsource family except Inter, JetBrains Mono and Caveat (typed signatures). `pdf/intent.ts` keeps only the CreateKind type; Home passes the create intent in the open options instead of a module flag.

## 7. Home is the front door; the workbench opens over it · _v0.1.0 (app.ts startApp, ui/home.ts Home, pdf/workbench.ts AppHooks)

formsld's Home led to decks and the workbench was a side door. In formpdf Home (same layout, tokens and nav as formsld's) opens PDFs by picker, drop or path, lists recents with forget, and starts Create from pictures or Merge; the workbench is created once at start (hidden) so agents can open a PDF into it at any time, opens over Home, and returns to Home on Close or the mark. Cancelling Create with no PDF open also returns to Home rather than leaving an empty workbench.

## 8. A menu bar in the workbench title · _v0.1.0 (pdf/workbench.ts constructor menus, key)

The workbench was the one formsld surface without menus. Its title now carries File, Edit, View, Tools and Help built from its own `Commands`, so every command shows its shortcut and Keyboard shortcuts can list them. The existing key switch still handles the common combinations first; F1, Mod+/, Mod+, , Alt+Mod+H and Alt+Mod+Z go through the command registry. Menus opened over the workbench take `--z-context` (they mount after it in #overlay-root).

## 9. Agent turns in the workbench history · _v0.1.0 (pdf/workbench.ts State.turn, agentCommit, agentTarget, undoAgent, state, report)

History states carry an optional turn id and agent name. `agentCommit` refuses when the window's current id is not the one the agent changed (the person edited meanwhile), otherwise commits like any operation, so plain Undo and Redo walk agent steps too. Undo agent turn (Edit menu, Alt+Mod+Z, the Undo turn button in the agent chip, or the MCP undo tool) travels to the state before the first state of the newest turn, and refuses when the newest state is the person's. `state()` is reported to the engine from syncChrome, deduplicated, so get_context always knows the open document.

## 10. Thumbnails in fixed slots and other shift fixes · _v0.1.0 (pdf/viewer.ts THUMB_W, THUMB_H, Thumbs.sync; styles/pdf.css; pdf/panels.ts syncDoc, syncMatches; pdf/workbench.ts show)

Measured with a PerformanceObserver under 4x CPU and 1.5 Mbps while exercising every tab and the agent flow. Thumbnails sized by aspect moved the whole list after a crop, rotation or merge; they now sit in 176 px slots with the page box (fitted into 120 by 156) at the top and the number at the bottom. Other fixes: minimum heights on the crop, header and footer, compress and redact notes; the Remove password section is always shown and disabled when the PDF is not protected; redaction matches turn stale (disabled, "in an earlier version") instead of collapsing when the PDF changes; the match count truncates and Select all has a fixed width; compare marks clear when page geometry changes; the status bar busy label and agent chip have fixed widths. The one shift left is a crop resizing its own pages.

## 11. Export to PowerPoint replaces PDF to deck · _v0.1.0 (pdf/panels.ts Convert pane, click pptx; pdf/api.ts pptxUrl)

The Convert tab's PDF to deck section (pages as slides or rebuild into a template) needed formsld's deck model and template catalog. It is now Export to PowerPoint (.pptx) with a page range and an Editable text boxes switch, delivered like Word export. The Extract tab's Add to deck button went with it.

## 12. The formpdf mark · _v0.1.0 (ui/brand.ts MARK; assets/formpdf_mark.svg)

Same family construction as the formsld mark (dark tile, red bloom, light paper with the cool to warm gradient, the stepped paint stroke with three trailing pixels, two text bars), with the paper drawn as a page with a folded corner and a text line in place of the easel. Favicon, apple-touch icon, splash and the Tauri icon set are rendered from it.

## 13. Command palette and the tool registry · _v0.2.0 (ui/palette.ts Palette, scoreCommand; pdf/tools.ts registerTool, mountTools, syncTools, TAB_WORDS; app.ts homeCmds; pdf/workbench.ts pdf-palette, host)

Acrobat hides tools behind an All tools page; the palette (Mod+K on Home and in the workbench, Help > Find a command or tool) searches every command by label and by synonyms, so "bates", "black out" or "powerpoint" find the tab that does it, and the matched synonym shows beside the result. Disabled commands stay listed, dimmed, with a reason from the command's optional `why` (Undo says Nothing to undo yet) or a fallback that knows whether a PDF is open. Ranking: enabled first, then match strength (exact, prefix, word start, substring, synonym, subsequence), then the twelve most recently run ids from localStorage (wrapped in try/catch; the palette works without it). It is a Dialog subclass so `anyDialogOpen` keeps global keys quiet while it is open; the head is hidden by CSS, the list has a fixed 336 px height so typing never resizes the box, rows are patched by command id, and focus moves by class only. On Home it lists Home's own commands plus the workbench commands that make sense without the workbench; in the workbench it lists the workbench's.

`pdf/tools.ts` is the seam the parity phases build on: a tool registers its tab, an optional pane section (HTML plus mount and sync callbacks) and its commands with synonyms. The workbench mounts every registered tool once after its panes exist, appends the section to that tab's pane, adds the commands to its command set (so menus, shortcuts and the palette see them), and calls each tool's sync from `syncChrome`. Existing panes in panels.ts stay where they are; new tools never edit them. No tool is registered in 0.2.0, so the mount and sync paths first run in 0.3.0.

## 14. Batch on Home · _v0.2.0 (ui/batch.ts Batch, fieldHtml; ui/home.ts View batch; app.ts home-batch; styles/batch.css)

Batch is a Home page (nav item and the palette's "Batch: run an action on many PDFs"), not a dialog, because a run takes a while and the person may want to watch it or leave. Files are uploaded as they are added (browser) or added by path, listed in a fixed-height list whose rows are patched by key with their state and, when done, the output file name. The action list comes from GET /api/pdf/actions filtered to batchable actions; every action's field group is rendered once when the catalogue arrives, while the page is still hidden, and switching action only toggles `hidden` on groups, so nothing is rebuilt and the box keeps its reserved minimum height. The action select is enhanced once: `enhanceAllSelects` at startup already reaches it, so Batch only enhances it if that has not happened (it rendered twice before the guard). Run posts the job, then polls every 500 ms, patching rows, the progress line and the output folder in their fixed slots; Download all fetches the zip through `deliver`. Drops on the Batch page stop propagation so Home's own drop (open or create) does not also fire. New rows are filled in `create` as well as `update`, because `patchList` only calls `update` for rows it already had (the palette had the same gap).

## 15. Resume on Home and the network list · _v0.2.0 (ui/resume.ts offerResume; app.ts start; pdf/workbench.ts WorkbenchOptions.restore, openRecent; ui/app-dialogs.ts PreferencesDialog Network; styles/shell.css .fs-home-sub.is-line, .fs-home-resume)

At start, Home asks GET /api/session. When the last window closed with unsaved changes it says "formpdf closed with unsaved changes in [name]. Reopen them · Discard"; otherwise "Pick up where you left off: [name]. Reopen · Dismiss". The line replaces the start page subtitle's content in place, so nothing moves: the subtitle is now one line with an ellipsis (`is-line`) and the two choices are text-styled buttons with the line's own height. Reopen opens that working copy with `restore`: the workbench switches to the saved tab, goes to the saved page, and, for a recovery, clears `savedId` so the Edited badge and the save-before-close guard apply again. Comments, field values and organize steps that were staged but never applied live only in memory and are not recovered.

Preferences gained a Network section listing every connection from /api/capabilities with its state and a sentence; its list has a reserved minimum height so the rows arriving after the dialog opens do not move the Done button.

## 16. Page tools and safe links · _v0.3.0 (pdf/annotate.ts PageTool, Annotator.custom; pdf/tools.ts ToolHost, pageTools; tools/overlay.ts PageLayers; pdf/workbench.ts host, openLink; pdf/viewer.ts ViewerHooks.link; pdf/api.ts act, actFile)

Registered tools that draw on pages (links, measuring, attachment pins) need pointer input on the page, which the Annotator owns. Rather than give each tool its own listeners, the Annotator gained one `custom` tool slot: while `tool` is `custom`, pointer down, move and up are handed to the active `PageTool` with page coordinates (points from the top left of the unrotated page), and switching tool cancels it. The workbench passes keys to it first (Enter, Backspace) and Esc still returns to Select. `ToolHost` gives tools `useTool`, the inline bar, the tab switch and the Ctx; `page` on a registered tool runs whenever a page view mounts so `PageLayers` can keep one overlay per page inside the page space (positioned with `calc(var(--k) * Npx)` like every other layer, so zoom and rotation need no code). Section and layer elements use `data-section` and `data-layer`, because `data-tool` already holds the workbench's tool mode. `pdfApi.act` and `actFile` call the engine's route for registered actions.

Following a web link used to call `window.open` with whatever the PDF said. Links now go through `openLink`: only http, https and mailto (without an attach parameter) are offered, in the inline bar with Open, Copy address and Cancel, and hosts with punycode labels (`xn--`) are named as look-alike letters. Page links still jump directly.

## 17. The Links tool · _v0.3.0 (tools/links.ts; tools/index.ts; styles/tools.css)

Edit > Links: Draw a link puts the page into a drag-a-box page tool (the box shows as a dashed overlay on the page while drawn and while pending), Goes to takes a web address, an email address or a page number (Enter adds), Link web addresses links every address in the text, and the list shows the links in the PDF with remove and click-to-show (scroll and pulse). Every change is one engine call that becomes a version, so Undo works. Two layout rules learned here: the note under the form has a reserved three-line height and both of its texts fit in it (a longer default text grew it by a line after Add and moved everything below), and the list keeps the order its rows already had and appends new links at the end, instead of re-sorting by page and pushing existing rows down. Both shifts arrived after the engine answered, more than 500 ms after the click, so they counted.

## 18. The Attached files tool · _v0.3.0 (tools/attachments.ts)

Edit > Attached files: Attach files picks any files and sends them as data URLs in one engine call (one version, one Undo step); Pin a file to the page picks one file, then a one-click page tool places its pin centred on the click and clamped to the page. The list shows document files and pins together, keeps its existing order when the PDF changes (the Links rule), and offers Save a copy (downloaded through `deliver`, so the desktop app asks for a path) and Remove. Clicking a pin row scrolls to it and pulses it.

## 19. Toasts and the comment list never move anything · _v0.3.0 (ui/toast.ts toast, expire; styles/shell.css #toast-root; pdf/panels.ts Comments section; styles/pdf.css .fs-pdfwb-annots-area)

Measuring several things in a row showed two shifts that were not the tool's own. Toasts: the stack was a bottom-anchored column, so a second toast pushed the first one up, and the container itself grew upward, which Chrome also reports. The stack is now `column-reverse` inside a fixed 220 px box: a new toast appears above the others, nothing that is showing moves, and an expired toast turns invisible but keeps its slot until every toast above it has gone too. Comments: measurements, pins and links-turned-comments appear in the PDF's comment list, and the list swapping its "No comments yet" block for rows moved every section below it. The list, its In this PDF heading and the empty block now share one fixed 260 px scrolling area.

## 20. The Measure tool · _v0.3.0 (tools/measure.ts; styles/tools.css .fs-pdf-measure, .fs-tool-listbox)

Comment > Measure: Distance (click, click, or drag), Perimeter and Area (click corners; double-click or Enter finishes, Backspace drops the last corner), Shift for 45 degree steps, Esc to stop. Pointer events carry no click count on pointerdown (`detail` is 0), so a double-click is two presses within 450 ms and 6 screen pixels. The drawing shows in an SVG overlay per page in page points (the overlay scales with zoom like every other layer) with the live value on a label. Snapping fetches `snap_points` for a page the first time the pointer moves over it and snaps within 9 screen pixels; Shift turns snapping off while it constrains angles. Each finished measurement is one engine call and one version, so Undo removes it; there is no staged state to lose on close. The scale is units per point: true size per unit by default, or calibrated by drawing over a known length and typing its real length; changing the unit converts the scale, and the scale is remembered per document key in memory and localStorage. Export CSV writes the PDF's measurements with a leading quote on cells that start with = + - @, tab or carriage return so a spreadsheet does not run them. The mode buttons blur when a mode starts, because a focused button turns Enter into a click that ended the mode instead of finishing the shape.

All tool lists (Links, Attached files, Measure) now sit with their empty note in one fixed 176 px box that scrolls; rows keep their height (`flex: none`) and the note sits in the same cell. Growing lists and a hiding note had moved the buttons under them.

## 21. Web page, rich text and Excel · _v0.3.0 (tools/exports.ts; ui/icons.ts fileCode, fileSheet)

A registered Convert section: one Pages box, a pictures switch for HTML and RTF, a tables-only switch for Excel, and three buttons that post the registered action through `pdfApi.actFile` and hand the file to `ctx.deliver`, so the desktop app saves through its dialog and the browser downloads. The file is named from the PDF's own name rather than the response header. The palette gets Save as HTML, Save as RTF and Save as Excel. Nothing in the section changes size while a conversion runs; busy state is the shared run indicator.

## 22. Check spelling · _v0.3.0 (tools/spell.ts; pdf/fill.ts current, setValue, carry; pdf/workbench.ts show; ui/app-dialogs.ts Spelling, langName, applyLang; app.ts; styles/tools.css .fs-spell-*)

Comment > Check spelling (F7 from anywhere) sends the comments and text boxes not applied yet and every editable text field's current value (typed or saved) as texts, and asks the engine to check the PDF's own comments too. Issues list in the fixed tool list box; picking one scrolls to it (the comment is selected, a field or PDF comment pulses). Change and Change all work where the text lives: a pending comment through `annot.update` (one undo step per comment), a field through `fields.setValue`, which patches the input in place, and PDF comments through one `spell_fix` call and one commit. Offsets of the remaining issues in the same text move by the length difference, so later fixes still land. Ignore drops one; Ignore all drops every case variant and keeps the word out of later checks in this session; Add to dictionary appends to the settings list.

Committing a version reset the form fields, which threw away typed but unapplied field values on every engine change, not only here. `fields.reset` now takes the pending values when the new version is the same document, `load` puts them back onto the fields that still differ, and `show` reloads fields straight away while values are pending, so a field fix survives a comment fix.

The detail card has fixed geometry: the word and its context are two one-line rows; six suggestion slots sit in a 3 by 2 grid of fixed cells and unused ones turn invisible (not hidden, which let the grid reflow); the no-suggestions note is absolutely placed over the grid. The first version moved the card 28 px when suggestions appeared, and chips of changing width nudged their neighbours. Preferences > Spelling has the language (from `capabilities.spellLanguages`, named with Intl.DisplayNames) and Your words (one per line); the language also sets the page's `lang`, so the browser's own underline in comment editing follows it.

## 23. Text and pictures on the page · _v0.4.0 (tools/content.ts, tools/richtext.ts, tools/formalign.ts, pdf/align.ts; pdf/tools.ts rendered, ToolHost.forms; pdf/annotate.ts custom tool skip; pdf/form.ts group, chosen; pdf/workbench.ts; styles/tools.css .fs-cx-*, .fs-rt-*, FkSans/FkSerif/FkMono)

Edit > Text and pictures has three modes on one page tool: Select, Add text and Add picture. Select draws a thin outline round every added item and existing picture on the visible pages (loaded per page from `items` only while a mode is on, because listing existing pictures interprets the page) and a solid frame with handles round the selection. Frames are rotated boxes (`transform: rotate`), so hit-testing turns the pointer into the item's own frame first. Handles are real elements with `pointer-events: auto` inside the non-interactive layer, so the pointerdown still reaches the page tool and the handle is read from the event target. Move, resize (corners keep the picture's shape unless Shift), the width of text, rotation (Shift for 15 degrees) and the crop handles change only a preview geometry while dragging; the frames move, the page does not. On release one `edit_items` call commits the change; the new geometry is written into the local list straight away (and an existing picture that became an item is added under its new id), so the frame stays put while the items are reloaded. Every change that re-renders a page waits for that page's `rendered` hook (a new Tool hook) before it ends, registered after the engine answers and before the commit, so whatever overlay was showing the change is removed only once the page shows it.

Text is edited in a contenteditable box laid over the page in page units (`calc(var(--k) * ...)`), in the engine's own fonts served from `/api/fonts` (font-display block, loaded with `document.fonts.load` before the editor appears), with kerning and ligatures off and the same line height, list indents and super and subscript offsets as `items.py layout`, so the page wraps where the editor did. While an existing item is edited, a picture of the page without that item (`items/under`) covers it, so the old text is not seen under the new; the cover and the editor are added in the same frame after both the picture and the fonts are ready. Run styles use execCommand with styleWithCSS off (b, i, u, strike, sup, sub, font color); paragraphs are the editor's div children with text-align and data-list and data-level, and `readParas` turns them into runs by walking tags and inline styles rather than computed styles (text-decoration is not inherited in computed style). Toolbar buttons prevent default on pointerdown so the selection stays in the editor; the selects and inputs restore the saved range after they change. The custom page tool ignores pointerdowns inside the editor (one guard in Annotator) so the caret and selection work normally.

Arrange works on items through the engine and on comments not applied yet by reordering the Annotator's list. Align and distribute use one function (`pdf/align.ts`) over axis-aligned bounding boxes: in Edit for items, pictures and comments, and in Prepare form for new fields, where Shift-click now adds fields to a group (`FormBuilder.group`, `chosen()`) and the form builder's select hook syncs the registered tools so the Align fields buttons enable. Make page text replaces a comment text box with page text at the same place and size.

## 24. Redaction options and marks in the file · _v0.5.0 (pdf/panels.ts Redact section, redactLook, loadMarks, syncAreas; pdf/api.ts redact)

The Redact section gained a fill colour, optional text on each box and a "Scanned pages" switch that sends `mode: "raster"`; both apply buttons (marked areas, and Redact all matches in Find text to redact) send the same look. Redaction marks already saved in the file (from another app or from `mark_redactions`) are counted when the Protect tab shows a document, with one comments request per document id (`marksFor`), and enable Apply on their own; the engine applies them with the drawn areas. The note line only changes text, so the section does not move. The warning now says what goes (text, pictures, shapes, comments and fields under each box) and that the rest of the page stays text.

## 25. Selecting and editing text already on the page · _v0.6.0 (tools/content.ts Txt, objects, ref, adopt, remap, convKey, editText, finishEdit, textFormat, pictureEdit replace, readPicture, sync; styles/tools.css .fs-cx-note)

In Select mode the engine's `paragraphs` load with the items and pictures of each visible page and become objects of kind `ptext` keyed `t:page:key`. They are hit after added items and before pictures already on the page, have only width handles like added text, and show a frame only when selected, so a page full of text is not covered in boxes. Everything that works on added text works on them: double-click or Enter opens the editor over a render of the page without that paragraph (`items/under?paragraph=`), the format controls send updates by `{page, paragraph}`, and drag, nudge, align, arrange and Delete send the same reference. Opening the editor makes no version; only finishing with a change sends one update that converts and edits together. `converted` maps the paragraph to the new item id (`convKey` builds "page:tkey"), and `adopt` and `remap` move it to the items list and the selection.

A commit reloads the page's objects while the call is still waiting for the page to be redrawn; the reload used to drop selected `p:` and `t:` keys that no longer exist before `remap` could turn them into item ids, so the selection vanished after a move. `pending` counts calls in flight and the reload leaves the selection alone while it is above zero.

The note names the font that edits will use: the document's own font when the engine can reuse it, with the bundled family for missing letters, or the bundled family when it cannot. The note keeps a fixed minimum height of four lines (`.fs-cx-note`) so a longer message never moves the controls below. A line spacing read from the page (1.455, say) is added to the Line spacing list as its own option instead of leaving the list blank. Replace… in the Picture row swaps the selected picture, added or already on the page, for a file, keeping its frame.

## 26. Make searchable (OCR) · _v0.7.0 (tools/ocr.ts; pdf/panels.ts find and text hints)

Convert > Make searchable (OCR) reads `capabilities.ocr` once and keeps the button disabled with the engine's sentence in the note when recognition is not installed, so the person learns what to do instead of meeting an error. Resolution, pages, skip pages with text, straighten and recognise again map to the action's fields; the call runs through `ctx.run` with a busy label that gives the page count and a rough time, and the result lands as a version with Undo like any other change. The note keeps the last result (pages, words, straightened, skipped) and has the fixed minimum height of tool notes, so its changing text never moves the controls. Find and Extract text now point to this section when a page has no text.

## 27. Scan · _v0.7.0 (pdf/scan.ts ScanDialog, askScan, setOptions; pdf/workbench.ts startScan, pdf-scan command, hero and menus; ui/home.ts scan; app.ts home-scan; ui/icons.ts scanner; styles/pdf.css .fs-scan-*)

Scan is reached from Home, the workbench's hero, File and the Open menu, and the palette. The dialog looks for scanners as it opens and lets the person type a network address instead; choosing either asks the scanner what it can do and fills Paper from and Resolution with what it offers. Every step that waits (looking, asking, a failure) writes one note line with a fixed minimum height, and option lists are replaced inside their own select, so the dialog never changes size. A sequence number drops answers that arrive after the person moved on. Make the scan searchable is ticked by default and disabled, unticked, when OCR is not installed; Add the pages to the end of the open PDF is enabled only with a PDF open. A new scan opens like a PDF created from pictures (unsaved until Save); scanning into the open PDF commits a version labelled Add scanned pages, so Undo removes them.

## 28. Certificate signing and signing requests · _v0.8.0 (tools/certsign.ts certsign and sigrequest tools; pdf/api.ts identity, trust, signedVersionUrl, joinCopy, SigReport; pdf/fill.ts signed fields; ui/app-dialogs.ts Signing preferences; styles/tools.css .fs-sig-*)

Fill & Sign gains Sign with a digital ID beside the drawn and typed signature. The panel lists IDs in a select, with New ID (name, email, organisation, password twice) and Import (a .p12 or .pfx and its password) in dialogs whose error line has a fixed height. The person picks an empty signature field from a list or draws a box on the page with a page tool on the shared page layer; the draft outline is one absolutely positioned node moved by style, never rebuilt. Appearance offers text only or a picture from a file, Certify offers forms, comments or none, and Lock fields and Add a timestamp are checkboxes whose labels never change (with no server set, the timestamp box is disabled and its tooltip points to Preferences). Signing commits a version, so Undo removes the signature.

The Signatures list reads the engine's report and patches rows in place: an icon for valid, unknown or invalid, the signer and the sentences, then Trust this certificate for unknown signers and Save the signed version. The row's tooltip is the certificate viewer (name, email, organisation, issuer or self-signed, validity dates, SHA-256 fingerprint), so checking a fingerprint before trusting needs no extra pane and nothing changes size. Save the signed version downloads the bytes that signature covers. When a PDF that carries signatures opens, a toast says so once and points to the list.

Request signatures is its own tool: signer rows (name and email) added and removed in place, a message, and Prepare request, which assigns the PDF's empty signature fields to the signers in order and records the request (with too few fields it says how many to add in Prepare form). Its status list names each signer as signed, next or waiting, with an email link for the next one, and Bring in a signed copy reads a file and asks the engine to join it as a new version. Preferences gains a Signing section with the timestamp server address. The form overlay hides Sign here on signature fields the engine reports as signed.

## 29. Accessibility tab · _v0.9.0 (tools/access.ts; pdf/panels.ts Tab and pane; pdf/workbench.ts TABS and set; pdf/tools.ts TAB_WORDS; styles/tools.css .fs-acc-*)

A tenth tab, Accessibility, holds four registered tools. Accessibility check runs the engine's check and keeps every rule in Acrobat's order in a fixed-height list, so a new result changes rows in place instead of moving them; after a check the list scrolls to the first failure. Four counters with fixed-width numbers sit above it. Each row says the status and the reason, its tooltip lists the findings with pages, and a Fix button (always present, hidden when the rule has no fix) runs that one fix; Fix what can be fixed runs all of them and checks again. A result older than the open version says so. Report downloads the HTML report.

Tags tags or retags the PDF with an optional language and title. Reading order shows the tagged regions of every visible page as numbered outlines on a page layer, fetched per page in small batches and only while the tab is open (a MutationObserver on the workbench's data-tab starts and stops it; CSS hides the layer on other tabs so nothing flashes). The list for one page selects a region, scrolls to it, retags it (Background marks it decorative) and moves it earlier or later; arrow keys move the selection. Alternate text steps through the figures one at a time in a fixed frame: a crop of the page render placed as a background once the picture has loaded, a text box, Decorative, and Save, which moves to the next figure.

## 30. Keyboard and screen reader pass · _v0.9.0 (pdf/workbench.ts shell, tablist, panes, busy; ui/dialogs.ts)

The workbench root was role application, which stops screen readers reading the panes as a document; it is now a labelled region. The tab bar follows the tabs pattern: arrow keys, Home and End move between enabled tabs and select them (the keys stop there so Home and End do not also jump pages), the selected tab is the only one in the Tab order, and each pane is a labelled tabpanel. The busy label in the status bar is a status region, so long jobs are announced. Dialogs are labelled by their title and keep Tab and Shift+Tab inside the dialog while it is open.

## 31. Print tab · _v0.10.0 (tools/print.ts; pdf/printjob.ts; pdf/viewer.ts openDocument; pdf/workbench.ts print, TABS and set; pdf/panels.ts; pdf/tools.ts; styles/tools.css .fs-prt-*)

Print is a pane, not a dialog. File > Print and Mod+P open the Print tab and focus its Print button, so a second Enter prints. Layout is Pages, Booklet or Poster; every option stays on screen and the ones that do not apply are disabled rather than hidden, so the pane never changes height. Any change asks the engine for the plan (debounced, with a sequence number so late answers are dropped) and the preview draws the current sheet in a fixed frame: each cell a clipped box holding the page as a background picture loaded off screen first, turned a quarter where the plan turns it, plus cut marks. When the sheet size or the plan changes, the sheet and its cells are new nodes rather than moved ones. Print asks the engine for the print PDF, renders its sheets at 200 dpi with pdf.js and prints them with an @page size equal to the sheet and no margin, through the Tauri print command or window.print; the old print path in the workbench moved into printjob.ts. Save print PDF downloads the same file.

PDF/A and PDF/X checks a level, lists each issue with its clause and whether converting fixes it, converts as an undoable version and checks again; PDF/X-4 takes the path of the printer's ICC profile. Preflight runs a profile, lists the checks with a fix button per fixable check, applies all fixups except gray (which stays a deliberate choice), and saves an HTML report.

## 32. Action lists, recording, form calculations and plug-ins · _v0.11.0 (tools/lists.ts; pdf/recorder.ts; pdf/api.ts rec and act; pdf/formcalc.ts; pdf/fill.ts; pdf/plugins.ts; pdf/tools.ts lateTools and registerTool; pdf/workbench.ts; ui/app-dialogs.ts Forms and Plug-ins; styles/tools.css .fs-lists*, .fs-plug-out, .fs-dlg-plug*, .is-invalid)

Tools > Action lists shows the built-in and saved lists with their steps and runs the chosen one on the open PDF as one undoable version (run_list, then the usual commit). Recording needs no separate model: pdf/api.ts already funnels every change through act() or a named helper, so each successful change appends its action and arguments to the recorder while recording is on (run_list, edit_structure and sign are left out, the first to avoid nesting, the others because they need a person each time). While recording, the host bar says so and offers Stop and save, which asks for a name and posts the steps, or Cancel.

Form calculations run in the window because that is where the person types. formcalc.ts reads the scripts the engine returned and recognises only the standard ones: AFSimple_Calculate (sum, product, average, minimum, maximum), simplified field notation (field names with + - * / and brackets, evaluated by a small parser rather than eval), AFNumber, AFPercent, AFSpecial and AFDate formats, the Number and Special keystrokes, and AFRange_Validate. Anything else is counted, and the form says how many custom scripts it does not run; no PDF JavaScript is ever executed. Calculations follow the /CO order and run after each input; a name sums every field with that name or under it. A formatted field shows its formatted text when it does not have focus and the raw value while editing, written into the input only when different. Keystroke rules cancel beforeinput for characters that do not fit; validation marks the field box invalid and says why in a toast and its title. Preferences > Forms turns all of this off.

Plug-in actions appear in the palette with the plug-in's name; a read result opens in the text dialog. A plug-in's window file is imported from the engine and handed a small API (registerTool with its id prefixed by the plug-in, pdfApi, toast, the dom helpers and icons); tools registered after the panes are built are mounted into their tab by lateTools, appended at the end so nothing above them moves. Preferences > Plug-ins lists each plug-in with its state and error and turns it on or off; turning one on asks the engine, then reloads the plug-in list in place.

## 33. Office files, reviews and XFDF · _v0.12.0 (pdf/create.ts; pdf/workbench.ts and ui/home.ts drops; ui/reviews.ts; ui/home.ts Reviews view and onView; app.ts; tools/xfdf.ts; pdf/api.ts recording; pdf/panels.ts PowerPoint note; styles/batch.css .fs-rev-*)

Combine files accepts Office files beside PDFs and pictures (by extension, since browsers give most of them no useful type); each row says Document, Slides or Sheet, and the note says they are converted. Whether LibreOffice is installed is asked once per session from capabilities; when it is missing the same note says so, so the dialog never grows a second line. Dropping Office files on Home or the workbench opens Combine files with them, in drop order.

Home > Reviews is a page beside Batch. It loads when shown (Home calls onView), with a sequence number so a slow answer cannot overwrite a newer one, and patches rows keyed by PDF and version: name with comment and reply counts, reviewers (all of them with counts in the tooltip), open, resolved and last activity in fixed columns with tabular figures, so counts changing on refresh never move anything. The header row and the empty state swap with hidden, and the status line has a reserved height. Opening a row opens that PDF on the Comment tab through the existing restore path.

Share comments on the Comment tab exports the open PDF's comments as an .xfdf download and imports one: the file is read in the window and sent as text, the result is an ordinary undoable version, and the toast counts comments, replies and what was left out. Imports are not recorded into action lists, because the list would carry the file's text.

## 34. Assistant tab and AI preferences · _v0.13.0 (tools/assistant.ts; pdf/panels.ts Tab and pane; pdf/workbench.ts TABS; pdf/tools.ts TAB_WORDS; live/agent.ts ai-answer; ui/app-dialogs.ts AI section and fillNet; styles/tools.css .fs-ai-*; styles/app-dialogs.css .fs-dlg-ai-*)

The Assistant is a tab like Print and Accessibility, with three registered sections. Ask this PDF says which provider answers (re-read from the engine before every request and at most every five seconds on sync, so a change in Preferences shows at once), asks or summarises, and renders the answer once into a box of fixed height that scrolls, so a long answer followed by a short one never moves the sections below; the status line under it reserves three lines for the same reason. Citations become small buttons that go to the page; quotations sit before them, and unverified ones are underlined in the warning colour with a tooltip. A sequence number drops late answers. With the agent as provider, the answer arrives as an ai-answer window tool call (dispatched as a fs-ai-answer event) or by polling, whichever is first, and Cancel withdraws the question.

Generate a presentation lists this PDF and any files added by path (patched rows), drafts the outline, and shows it as editable inputs: title, subtitle and per slide a title and one point per line, with the source pages under it. Removing a slide removes that row and renumbers the rest in place. Create presentation sends the edited outline, so what is saved is what is on screen. Generate a picture sends the prompt with the current page and a size for the chosen shape and commits the result as an undoable version.

Preferences gains an AI section: provider, model, server, API key (a password field that is cleared after saving; the placeholder says whether a key is stored), picture server for local pictures, and Test the connection. Fields that do not apply are disabled rather than hidden, so the dialog keeps its height. Saving refreshes the Network list in place through the same patch function the dialog already used, now a method.

## 35. Tauri packages matched to the desktop crate · _v0.13.1 (package.json; package-lock.json)

The desktop build stopped at `tauri build` with "Found version mismatched Tauri packages": src-tauri resolves the tauri crate at 2.12.2 while `@tauri-apps/api` was pinned at 2.11.1, and the CLI refuses a minor-version gap. `@tauri-apps/api` and `@tauri-apps/cli` are now pinned at 2.12.1, the pair the other form-family apps already ship, and the lockfile was regenerated by npm for those two pins. A clean Linux run of `./formpdf_oc_install`, `./formpdf install-desktop` and `./formpdf desktop build --bundles deb` now ends in `formpdf_0.13.0_amd64.deb`.

## 36. The agent dock · _v0.14.0 (ui/terminal-dock.ts TerminalDock setOpen, ensure, mount, connect, resizer; ui/chat-pane.ts ChatPane, AdoptDialog; ui/markdown.ts MarkdownStream; io/events.ts Events; styles/dock.css; tokens.css --z-dock; app.ts dockCmds; pdf/workbench.ts showPage)

Ported from formlit 0.45.3. The dock is one section appended to body, not part of the workbench, so it works on Home and in the workbench alike: opening it sets --fs-dock-h on the root and the class is-dock-open, and dock.css moves the bottom edge of .fs-home and .fs-pdfwb up by that height, so nothing is covered and nothing is rebuilt. Its stacking layer is the new token --z-dock (950), below dialogs. The height is dragged on a 6 px separator and kept per viewer in localStorage fs-dock-h (wrapped in try, clamped to 160 px and three quarters of the window).

Each tab is an xterm 6 Terminal with the fit addon only; a ResizeObserver on the stage refits the active tab and sends a resize frame when columns or rows change. Hiding the dock keeps every program running; closing a tab ends it. Ctrl or Cmd+J is let through xterm by attachCustomKeyEventHandler and handled by a capture-phase window listener in app.ts, because the workbench's own key handler stops propagation; it runs the dock commands through the workbench registry so rebinding still applies. When the dock opens with nothing in it, the Chat tab opens first, since most people want to ask rather than type shell commands.

The ask line sends the open PDF's name, page, tab, doc id and path as context (the window remembers the last DocState from the doc hook); in Chat it goes to /api/chat/send, otherwise it starts or types into the Claude Code tab. The Chat pane appends nodes only: finished Markdown blocks render once and the unfinished tail is a single text node, tool chips are appended and change only their status class, page numbers from tool arguments become p. N buttons that call Workbench.showPage. New Chat removes the message nodes but keeps the empty-state paragraph, which reappears in place. Images from tool results are fixed at 260 by 180 attributes so the log does not jump when they load.

## 37. The command catalogue · _v0.14.0 (ui/commands.ts Command, CommandParam, Commands.onChange, call; automation/catalogue.ts Catalogue list, describe, run, runMany, mirror; live/agent.ts list_commands to run_commands; app.ts catalogue; pdf/workbench.ts pdf-go-page)

The formvis command shape: group, description, when, typed params, mutates and risky on each command, and run takes params. Most formpdf commands do not set those yet, so the catalogue fills group from id patterns (File, Edit, View, Tabs, Tools, Agents, Home, Help) and mutates and risky from two small sets; a command that sets them wins. The dock commands are window-only and never listed to agents, because an agent opening a terminal inside the window it drives would loop. Parameters are checked before running (required, type, enum, min, max), an unavailable command answers with its why, and an unknown id answers with up to five near ids. The registry calls onChange on add and remove; the catalogue debounces that by 400 ms and posts the whole list to the engine, so late tools and plug-ins appear in the catalogue as they register. window.formpdf.catalogue is set for the console and scripts. pdf-go-page is the first command with a parameter; from the palette, without one, it focuses the page box.

## 38. Threading text boxes and the fonts dialog · _v0.15.0 (tools/content.ts selectedText, threadSelected, unthreadSelected, growStory, FontsDialog, showFonts, commands tool-thread-text to tool-fonts; styles/tools.css .fs-fonts-*)

The four commands are the first tool commands written with the full catalogue fields (group, when, mutates, why), so agents see why they are unavailable. Thread uses the selection order: the first selected box is where the story starts. All three thread commands go through act() (one undoable version each) and then reload the page items, because a thread change can resize frames on other pages and add pages. The fonts dialog patches its rows by font name, so opening it again on another PDF updates rows in place; patchList does not call update for nodes it creates, so create fills the row through the same function. Font names are marked data-no-i18n for the language phase. Not drawn yet: in and out ports on frames and an overflow marker on the last frame (drawn from v0.16.0, entry 39).

## 39. Thread ports, move to page and Edit with · _v0.16.0 (tools/content.ts paintBox ports, linking, selectTool down, move, up and the follower double-click; moveToPage; FontsDialog onMap, EDIT_WITH; mapFont; styles/tools.css .fs-cx-port, body.fs-is-linking)

Ports are drawn inside each text box's overlay markup, in the same string paintBox already compares before writing, so a repaint that changes nothing touches no node. Only the out-port takes pointer events; a press on it starts linking instead of a move, a press that does not travel more than 4 px counts as a click (which continues an overflowing story on new pages), and a release is hit-tested against the page objects so the target is whatever box is under the pointer, including empty frames. The overflow plus is drawn with two pseudo-elements, no icon. While linking, body carries fs-is-linking so the alias cursor holds across the page. The in-port fills when the frame continues a story; the out-port fills for any threaded frame because the next frame may be on a page not loaded yet. A double-click on a follower opens the first frame's editor when that frame is loaded, and otherwise says to edit the first frame, because a follower's own paras are empty and saving them would replace the story.

Move to page validates against the viewer's page count, skips items already on that page, and returns {page, moved} so agents see what happened. Edit with in the Fonts dialog is one select per row, delegated from the list, set in place from the report; a change commits a font_map version and reloads items, which refetches every loaded page because the document id changed.

## 40. Existing shapes in Select · _v0.17.0 (tools/content.ts Shape, shapes, shapeKey, flush paths, objects, hit, handlesFor, applyGeo, editShapes, styleShapes, sync shapeOn; styles/tools.css .fs-cx-swatch)

Shapes load in the same flush as items (a second action call in parallel, which fails soft to no shapes), are keyed s:[page]:[op], and are only offered in Select mode. They are hit last and smallest first, so text and pictures win over the artwork under them and a small shape inside a big one can be picked; lines get a 2 pt minimum box so they can be clicked. Only selected shapes draw a box, because a page may hold thousands of paths. A move sends dx and dy from the preview, colour and opacity come from the new Shape group, and each goes through editShapes, which commits one version and rewrites selected keys with the engine's op mapping before reloading. Delete, arrange and crop skip shapes; deleting artwork is redaction's job.

## 41. Page boxes and bleed, spot colour command · _v0.18.0 (tools/boxes.ts shownBoxes, layers, paint, load, sync, addBleed, clearBleed, setShow, commands tool-add-bleed and tool-show-boxes; tools/index.ts; styles/tools.css .fs-bx-*; tools/content.ts tool-shape-spot, commands typed Command[])

The boxes come from one boxes read per document version (all pages), cached by doc id and refetched after every bleed change. They are drawn in a PageLayers layer, one node per box kind patched by key, positioned relative to the crop box because the viewer shows the crop box and bleed may have grown the media box past it; the bleed box therefore runs past the page edge on screen, which is the point. The layer has no pointer events and no z-index of its own; the box tags are white chips so they read on any artwork. The show choice is a per-viewer convenience in localStorage fs-boxes-show, wrapped in try. Add bleed turns the overlay on so the result is visible. The spot command takes name and cmyk as required parameters, so from the palette without them it explains what it needs; agents and the CLI pass them. content.ts's commands list is typed Command[] because array literals with different params shapes otherwise widen past the Command type.

## 42. PDF/X version, check and PDF 2.0 in Print · _v0.19.0 (tools/print.ts section xver, xnote, xcheck, pdf20; convertPdfx version; checkPdfx; savePdf20; syncStd; commands tool-pdfx-check, tool-pdf20)

The check result is one sentence in a note paragraph that already holds a sentence before any check, so the panel does not grow or shift when the result arrives: it either confirms the level and PDF version or names the first three findings and how many more. Both actions flush pending edits first, like the other Print actions, so the check sees what is on screen. Convert uses the chosen version in its busy text, undo label and toast. checkPdfx returns the report, so run_command tool-pdfx-check hands agents the same findings the window shows.

## 43. Preflight as you work · _v0.20.0 (tools/print.ts AUTO_KEY, pfAuto, scheduleAuto, autoRun, flagBadge, syncPf, fillCheck data-page, mount auto and profile listeners, preflight tool sync; styles/tools.css badge and linked rows)

The trigger is the preflight tool's sync, which the workbench calls after every change through syncChrome, whether or not the Print tab is open. scheduleAuto waits 900 ms after the last change and runs only when the stored report is for another document version and none is in flight for this one; a newer version arriving while a run is out simply schedules again when it returns. autoRun calls the action directly instead of host.ctx.run, so no busy indicator flashes and pending edits are not flushed (flushing would end text editing); the manual Run button keeps the flush and the indicator. The badge is the tab's data-flags attribute shown by ::after, positioned against the tab, so the tab row never reflows; it counts failures and warnings, not notes. A row with a page in its findings gets data-page and goes to the first one through viewer.goTo; the Fix button inside the row is excluded from that click. The setting is a per-viewer preference in localStorage fs-pf-auto, on by default.

## 44. Output preview · _v0.21.0 (tools/output.ts layers, want, pump, loadInks, setInk, sync, fill, setHide; command tool-output-preview; styles/tools.css .fs-sep-shot, .fs-sep-inks, .fs-sep-chip)

The overlay is an image laid over each page through PageLayers, so the pdf.js page underneath is never re-rendered and turning inks back on is just hiding the image. Pages ask for their render when their layer paints, which happens as they come into view, and the queue sends one request at a time so a long document does not fire dozens of renders at once. Renders are cached by document version, page and ink set (60 at most), so toggling back to a set already seen is instant. A new document version reloads the ink list and clears the cache; hidden inks that no longer exist are dropped. tool-output-preview validates the names against the ink list and returns the hidden set, so an agent can show a plate and read back what it did.

## 45. Workspaces · _v0.21.0 (pdf/workspace.ts Layout, BUILT_IN, Workspaces use, saveAs, reset, remove, commands, customCommands, menuItems, refresh, apply, syncNotes, wire; pdf/workbench.ts construction, ws-menu, Window menu, syncChrome refresh; pdf/panels.ts ThreadView export, wantComments, onThreads, comments; styles/pdf.css workspace block and breakpoints; styles/tokens.css --z-float)

The workbench grid was not rebuilt: the side, a divider, the centre, a divider and the panel stay in the DOM in that order, and the arrangement is three custom properties (columns, rows and named areas) on .fs-pdfwb-main, computed in apply and written only when they change. Moving the panel left, right or to the bottom is a different areas string; floating takes it out of the grid with position fixed and the --z-float token. Nothing is moved in the DOM, so every listener (the panes delegate on their own root) keeps working. Under 1024 px the old two-column behaviour wins through matching [data-ws] rules in the media queries. The attributes are data-ws-side and data-ws-panel: the first version used data-side, which the workbench's side-tab click handler matched with closest('[data-side]'), so clicking anything in the main area switched the page list to a view that does not exist and the thumbnails vanished. Sections are filtered per pane: if a pane has any section the workspace lists, the others are hidden; tabs not in the workspace are hidden unless open. The comment list under the pages is fed by Panes.onThreads at the end of syncAnnots, and wantComments lets the stored comments load outside the Comment tab. Arrangement changes are saved to the current workspace (edits for built-ins, which Reset removes; the saved layout itself for your own), in localStorage fs-workspaces through remember and recall, the same per-viewer store as the page layout.

## 46. Share comments: page range, status summary, text changes · _v0.22.0 (tools/xfdf.ts Imported, plural, said, importData, importXfdf, exportChanges, section, commands tool-xfdf-import params, tool-changes-export)

Import is split into importData (the engine call and the undo step) and importXfdf (the file picker), so the command can take the XFDF text from an agent and the button can take a file, with the same summary either way. The summary separates what was recognised under another name from what was simply already here, because those are the cases a reviewer asks about. Export text changes reads the JSON it is about to save so the toast and the command result can say how many changes there were, including none, rather than saving an empty file silently.

## 47. Alt text drafts and Tag correctness in Accessibility · _v0.23.0 (tools/access.ts Region.weak, needsAlt, drafts, draftsFor, drafting, draftSay, draftAsk, draftAlt, syncAlt draft fill and note, saveAlt, section draft button and note, command tool-access-alt-draft, FIX_LABEL headings and spans, CHECK_INTRO)

A draft is filled into the box only when its figure is shown with reset, and only if the figure has no alternate text or a placeholder one, so a draft can never overwrite text the person typed; the note says whether what is in the box is still the AI's. The draft button counts the figures still needing text and turns into a waiting state while the agent works; the poll stops after 15 minutes or when the document changes. The button's label has its own class: the first version wrote the label into the first span, which was the icon, and the text overflowed onto Save, so a click on Save started another draft (found by the browser test's click going to the wrong element). The intro was shortened to the length of the results line that replaces it, because the longer one made the rule list jump up 52 px when a check finished.

## 48. Whiteout marks, redaction log and Undo redaction · _v0.24.0 (pdf/api.ts Area.white, RedactEntry, Redacted, redact maps white areas to colour and overlay; pdf/annotate.ts whiteout, area data-white and title; pdf/panels.ts Ctx.undo, Redact section kind switch and note, Redaction log section, redLog, syncRedLog, redRow, redLogCsv, click cases redact-black, redact-white, redact-row, redact-undo, redact-log; pdf/workbench.ts ctx undo; styles/pdf.css whiteout mark, rmode, redlog list)

Whiteout is a property of a mark, not a separate tool, so marks of both kinds sit together, move and resize the same way, and a selected mark changes kind from the same switch. The log is held per redaction with the version it produced and the version before, which is what lets the section say whether Undo redaction is the next step (the window is on the redacted version), whether it has been undone (the window is on the version before), or whether later changes have to be undone first. It lives at the end of the Protect tab: inside the Redact section, appearing after a redaction pushed Metadata and Remove hidden information out of view, a shift the browser test reported. The rows mark the removed words with data-no-i18n for the language pass. The saved CSV is built in the window from the log it already has; nothing is fetched or kept on disk by formpdf.

## 49. Large-file mode · _v0.25.0 (pdf/viewer.ts KEEP_PREVIEWS, LARGE_PAGES, LARGE_BYTES, SETTLE_LARGE, TEXT_IDLE, PreviewUrl, PageView preview, previewKey, shown, Viewer large, previewUrl, load range options, previewScale, loading, onScreen, previews, pump settle, render, idle, busy, decorate, idleText, evict, scroll handler, Thumbs preview path; pdf/api.ts previewUrl; pdf/workbench.ts load bytes and preview; styles/pdf.css .fs-pdf-preview, .fs-pdf-thumb-img; tools/print.ts scheduleAuto pause)

The slow part of a scanned page is decoding its picture, and pdf.js does that in its worker but paints on the main thread one or two pages at a time. The engine already renders with pdfium in its own process, so a small JPEG of the page from the engine is the first pass and pdf.js the second; the preview is an image under nothing, absolutely positioned inside the page's fixed-size box, so swapping it for the canvas moves nothing. What made the difference in the measurements was ordering, not speed: the first version requested every page in the prefetch margin and every thumbnail at once, the engine renders one page at a time, and a jump waited behind a queue (median 573 ms). Now at most three previews load, pages on screen go first and alone when they are waiting, requests for pages scrolled past are cancelled by clearing src, previews are started in the scroll frame itself rather than after the IntersectionObserver callback, and thumbnails wait until no preview is loading and scrolling has stopped (median 146 ms). Large mode is also where pdf.js is told not to fetch the whole file (disableAutoFetch, disableStream, 1 MB ranges, which FileResponse serves), where text layers and links wait for scrolling to stop for 350 ms, and where Check as I work pauses, because a full preflight of a large scan is minutes of engine time.

## 50. Interface languages · _v0.26.0 (ui/i18n/langs.ts LANG_CODES, LANG_NAMES, LANG_PARENT, isLang; ui/i18n.ts LOADERS, t, setLanguage, startLanguage, onLanguage, page translator SKIP, translateText, translateAttrs, walk; ui/i18n/<code>.ts tables; app.ts startLanguage before the interface, startPageTranslator, engine setting language; ui/app-dialogs.ts Language > Interface; setup/i18n.py keys and parity; backend routers/system.py accepts language)

The design is formvis's so the two apps behave alike: English text is the key, nothing in the templates changes, and a MutationObserver translates text and three attributes by exact match where they land, before the browser paints, keeping the English per node so any later language (or English) can be put back. formpdf keeps one table per language rather than formvis's three parts, because its 1417 strings fit comfortably in one module each; each is loaded with a dynamic import only when chosen. t() also sets aside a trailing ellipsis character, which formpdf uses where formvis used three dots. What must not be translated is excluded by selector rather than by marking every place: the PDF pages and their overlays, text layers, the terminal, chat messages and rendered markdown, the document name, comment and note text and bookmarks, inputs' values, and data-no-i18n (the language picker itself, the redaction log's removed words). The language is remembered in localStorage so the first paint is already translated, and in the engine settings so it survives a change of app origin. setup/i18n.py reads the keys from the source the same way the translator will meet them (template text between tags, the three attributes, capitalised quoted strings that are not code) plus the accessibility and preflight rule names the engine sends, and parity checks every table against that list, including that placeholders and markup survive. Strings assembled at run time from numbers and names (counts in toasts and notes) are not translated yet; they need t() around their fixed parts.

## 51. Run-time messages by pattern · _v0.27.0 (ui/i18n.ts Pattern, compiled, look, plain, patternsFor, fromPattern, t; setup/i18n.py _templates, MARKUP, patterns with hints, parity subset rule for holes, holes; ui/app-dialogs.ts applyLang writes data-spell-lang)

Wrapping every message in t() would have meant editing a few hundred call sites by hand; instead the templates themselves became keys. The extractor walks every template literal (nested templates stay inside their expression), turns each value expression into {0}, {1} in order, treats expressions that produce markup (icons, rows, maps, joins) as boundaries like tags, and keeps segments that read as text. The translator compiles a table's hole keys into anchored regular expressions, filtered by the literal text before the first hole and tried longest prefix first, only when no exact entry matched, so ordinary text costs nothing extra. Captured values are themselves looked up exactly, which translates a command or tab name inside a message. English builds plurals with expressions like n === 1 ? '' : 's'; those became holes too, and the translators were told to drop them and write a form that reads for any count, so the parity rule for hole keys is that a translation may use fewer holes but never one that is not in the key. A composed label made of two strings joined in code (Undo plus an action label) is still not matched. The spelling language had been written to the page's lang attribute, which is why French showed en-US after a reload; it now goes to data-spell-lang, and lang belongs to the interface language.

## 52. Resize, delete and blend for existing shapes · _v0.28.0 (tools/content.ts handlesFor shape handles, applyGeo to box, remove shapes through editShapes, Shape row blend select, styleShapes blend; ui/i18n tables)

A selected shape now gets the same eight handles as a picture, minus rotation, which the engine edit does not take yet. The drag reuses the picture geometry code, and on release the window sends the new box only when the size changed, otherwise the plain move it sent before, so a move is still a move in the undo list. Delete and Backspace send remove edits for the selected shapes in one call and one undo step, named by count. The blend select sits in the Shape row next to opacity and writes the PDF blend mode name; its labels follow the British spelling of the rest of the interface (Colour dodge), and the translations use the names the layout apps use in each language, so a designer finds the word they know.

## 53. A finding goes to its object · _v0.28.0 (tools/print.ts PCheck finding box, fillCheck data-key, showFinding, click handler)

A check row stands for every finding of its kind, so clicking it again moves to the next finding, wrapping round; the position resets when the list changes which check the row shows. A finding with a box scrolls to it and outlines it with the comment pulse, which is drawn inside the page layer in page points and so fits at any zoom; one without a box still goes to its page. The outline fades as the pulse does, so nothing stays on the page to be mistaken for content.

## 54. Drop on a thumbnail, groups and box edges · _v0.29.0 (tools/content.ts dropPage, dropMark, members, pick, groupShapes, Ctrl+G and Ctrl+Shift+G, commands tool-shape-group and tool-shape-ungroup; tools/boxes.ts EdgeDrag, bindEdges, setBox, shownBoxes override; styles/pdf.css .fs-pdf-thumb.is-drop; styles/tools.css .fs-bx-h)

Moving to another page by dragging reuses the move drag rather than a new gesture: the viewer already captures the pointer, so the move keeps arriving while the pointer is over the page list, and elementFromPoint finds the thumbnail under it. Dropping there runs the same Move to page as the command, so nothing new can go wrong between the two. A group is selected by expanding the clicked shape to every shape with its group id on that page; moves, recolours and deletes already worked on several shapes, so the group got them for free, while resize stays a single-shape action. The page box edges are drawn in the box overlay itself and only take the pointer while the Print tab is open, so they never get in the way of selecting or commenting near a trim line. The drag repaints only the box being dragged from a temporary copy and writes once on release.

## 55. What the extractor missed · _v0.29.0 (setup/i18n.py CODEISH semicolons, clean unescapes entities, EXPR, keys text beside expressions, TEXT spaced >)

The parity check could only promise that every key it found was translated, and three rules made it miss strings on screen: any semicolon counted as code, which also caught every &gt; and &amp;; text beside a template expression was skipped whole, which is every button drawn with an icon; and a > in a sentence ended the text, cutting menu-path sentences in half. Each rule now matches what the page translator sees, since the translator works on text nodes and the icon is a separate node. That surfaced 96 strings that had been English in every language since the tables were written. Two wrong terms found while checking were fixed as well: Danish used the word for waste for bleed, and Turkish had the same name for two tabs.

## 56. Engine messages in the interface language · _v0.30.0 (setup/i18n.py EXC, _py_texts, engine, TF, patterns semicolons; ui/i18n.ts tf, fromPattern depth; pdf/workbench.ts failure toast; tools/print.ts and tools/access.ts row text)

The engine's messages reach the window word for word, so they are translated where they land like everything else rather than by giving the engine a language: agents and the command line keep reading English, and the engine stays free of interface state. The extractor reads them from the engine's Python with ast rather than by pattern, which gets f-string values, string joins and conditionals right; a value becomes a hole, and messages that read as code are left out. Two window spots glued an engine sentence to window text in one text node, which no table entry can match; tf() translates a template and each value on its own, and pattern values are themselves matched against patterns, two levels deep, so a toast that wraps an engine error with numbers in it reads whole. Still English: the bracketed page lists preflight adds to a sentence, and messages an agent is meant to read.

## 57. Installed fonts in the Font select · _v0.30.0 (tools/richtext.ts Font family string, SYS, familyCss, loadFonts; tools/content.ts sysFams, loadFamilies, familyLabel, fillFamilies, sysOptions, SYS_GROUP, Fonts dialog Edit with)

The window asks the engine once per session for the installed families and adds them to the Font select and the Fonts dialog as their own group after the kit's three. The editor needs no web font for them: the window runs on the same computer, so CSS can name the installed font directly, which also means what you type looks like what the engine will embed. The group is appended once the list arrives, inside the select, so nothing on the panel moves.

## 58. Group frame, file marks and PDF/VT records · _v0.31.0 (tools/content.ts groupFrame, Drag group, group resize in move, paintBox framed; styles/tools.css .fs-cx-box.is-group; pdf/panels.ts redact-take; tools/print.ts makeVt, PDF/VT records block, command tool-pdfvt)

The group frame is a painted object of its own, keyed grp:<id>, that exists only while the selection is exactly one group; it lets clicks through to the shapes and only its handles take the pointer, so selecting and moving work as before. A resize scales every member's box about the frame and sends them as one edit, so undo is one step. Edit marks in the file is disabled rather than hidden when there are none, so the Redact section never changes height. The Make PDF/VT command reports an engine refusal to the agent as a failure, not just as a toast, and a pages_per_record parameter wins over whatever the panel's Records select shows.

## 59. Command metadata, the commands reference, the kept log and the first paint · _v0.32.0 (automation/command-meta.ts META; automation/catalogue.ts entry, Forms group; setup/agents.py catalogue_file, commands_reference, generated, sync; pdf/panels.ts redHide, redWords, loadRedLog, redaction log section; ui/i18n.ts startLanguage ask, remembered; app.ts; setup/i18n.py regex literals, block comments, nested templates)

Command descriptions live in one file rather than in each tool's registration because they are written for agents and change together; a tool's own text still wins, so the few commands that already explained themselves keep doing so. The reference agents read is generated from the catalogue the window publishes, not from the source, so it lists exactly what the running app offers, plug-ins aside. The kept redaction log loads only when the Protect tab shows a document that has no log in this session, and loses to a live one if the two race, which the browser test caught (the kept copy replaced the words a moment after a redaction). The first paint waits for the engine's language only when this browser has never remembered one, at most 1.5 s, so every later start stays immediate. The extractor's scanner now skips regular expression literals and block comments and descends into nested templates; a quote in /[",\n]/ had been pairing the wrong backticks for the rest of three files.

## 60. Findings that cycle in Accessibility, explanations in every language · _v0.33.0 (tools/access.ts Finding box, pick cycles and outlines; setup/i18n.py PIECES, _rule explanations; ui/i18n.ts value trim)

The Accessibility tab now treats a rule's findings the way the Print tab does: each click goes to the next one and outlines it when the engine gave it a box, which the measured contrast findings do. The rule explanations had never been extracted, so the whole tab explained itself in English; the extractor reads them now, along with the page-list pieces messages are built from, and the translator matches a captured value without its surrounding spaces and puts them back, so a page list inside a sentence translates in place. Count phrases built in English in the engine ("3 figures have") still arrive in English inside the translated sentence; several languages place them as a label to keep the sentence grammatical.

## 61. A single section floating over the pages · _v0.34.0 (pdf/workspace.ts Layout floats, syncFloats, toggleFloat, sec drag; styles/pdf.css .fs-pdfwb-sec.is-ws-float, .fs-ws-pop)

Floating a whole panel already existed, but one often wants only the Layers or Colour section next to the page while the rest of the panel stays docked. The section element itself becomes fixed rather than being cloned into a new window, so every control inside keeps its listeners and state, and docking is just removing the class. Its position and width belong to the workspace layout, so each workspace remembers its own floating sections and a round trip through another workspace brings them back where they were. The pop button sits in padding every section title reserves from the first paint and stays invisible until hover, so showing it moves nothing, and the stacking order comes from the --z-float token like every other floating surface.

## 62. Count-aware words and rule rows in two nodes · _v0.35.0 (ui/i18n.ts COUNTED, counted, fromPattern, tf; setup/i18n.py counted_ok, PLURAL, two-part limit 9; tools/access.ts and tools/print.ts status and sentence spans; docs/MANUAL.md Languages)

English has two forms of a noun after a number, and the keys can only say one or other; Russian, Ukrainian, Polish and Czech need three or four. Rather than more keys per message, a translation names its forms inline, {0|one:..|few:..|many:..|other:..}, and the window chooses with Intl.PluralRules for the interface language, so the rules are the browser's CLDR data and nothing is coded per language. The selector prints only the word, so the number stays a normal hole a translator can place anywhere. Selectors are checked by parity like holes. The rule rows had put the status and the sentence in one text node, which after a language switch made the pattern read "Failed. 3" as the count; two spans in the same line keep the row's look and let each part translate whole.

## 63. Deep zoom · _v0.36.0 (pdf/viewer.ts PageView detail, details, tooBig, dropDetail, renderDetail, scroll timer, pump; styles/pdf.css .fs-pdf-detail)

Splitting every page into a grid of tiles would change how every page draws, its eviction, its text layer and its previews, for a problem only very large pages at high zoom have. So the page keeps its one canvas, capped at 16.7 million pixels as before, and only when that cap makes it softer than the screen does a second canvas cover what is on screen plus half as much again around it, drawn at full resolution with pdf.js's own transform. It is positioned in percentages so a zoom gesture scales it with the page rather than leaving it in the wrong place, and it is redrawn when the view leaves its area or after a zoom, without waiting for the whole page, which at 800 percent on an A0 poster takes several seconds. Its size is bounded by the screen, not the page, so memory stays flat however far one zooms in.

## 64. Labels joined in code · _v0.36.0 (setup/i18n.py one-word labels; ui/i18n.ts pattern order, lowered; ui/chat-pane.ts memory meter; tools/access.ts tagging toast)

The extractor's two-word minimum kept out noise but also every action label built as a verb and a value. A leading capital word followed by a hole is specific enough to be a label. The risk with a pattern such as "Page {0}" is that it matches any text starting with "Page", so ties between patterns with the same literal start now go to the longer key, which has more fixed text to match. History labels lowercase a kind name to read naturally in English ("Add highlight"); rather than change every label, the translator looks the value up under its capitalised key and lowercases the translation, which is right for every interface language but German.

## 65. Messages joined from parts · _v0.37.0 (ui/i18n.ts joined, SEPS, CJK_SEP, list-mark guard, count guard, value order; setup/i18n.py count parts, colon labels, value-and-stop starts; tools/xfdf.ts said; tools/ocr.ts; pdf/workbench.ts, pdf/form.ts, pdf/panels.ts lists; tools/print.ts PDF/VT sections)

A message joined from parts in code has no single English text to key, and changing each one into a fixed sentence would lose what makes them useful: they list only what happened. So the parts become the keys. Each is rewritten as a whole phrase with only its count as a value, and the translator, finding no key for the whole, splits on the list marks the code uses and translates the parts, all or nothing, so a message is never half translated. The rules that keep this from breaking other text come from the failures the browser runs showed: a comma list of page numbers is one phrase (every part of a comma list must have words), a pattern hole may not swallow a list mark its key lacks, a value that is itself a list is split before patterns are tried, and a count-aware word accepts only a number. Sentences that wrap a list now take the list as one value, which gives them a key with a fixed start that is tried before the bare count phrases.

## 66. Carry comments in the Comment tab · _v0.39.0 (tools/xfdf.ts carriedSaid, carryFrom, pickCarry, tool-carry-comments; automation/command-meta.ts)

Carrying lives beside the XFDF import in Share comments because it is an import whose source is another PDF. The reviewed file is opened into the library first, as Compare does, so the engine reads it by document id and never needs a path from the browser; an agent can give a path instead. The result is reported in parts with only counts as values, so it translates part by part like the other joined messages.

## 67. veraPDF in the window · _v0.40.0 (tools/verapdf.ts veraInstalled, runVera, showVera; tools/access.ts PDF/UA section, claimUa, veraUa; tools/print.ts Outside check; styles/tools.css fs-vera-note)

The same report shows in two places, the Accessibility tab for PDF/UA and the Print tab for PDF/A, so one module asks the engine once per session whether veraPDF is there and fills a note and a list in either. When it is missing the buttons are disabled and the note says how to install it, rather than hiding the section, so the panel keeps its height. The verdict sentence is built in the window from the report's fields instead of shown as the engine wrote it, so it is a pattern every language can translate; veraPDF's own rule descriptions stay in English, like the ISO clause texts in the PDF/A list. The note has a fixed height because the verdict changes length with the profile name.

## 68. The right-to-left fix in the check list · _v0.41.0 (tools/access.ts FIX_LABEL rtl)

The new rule needed no new control: its Fix button is the row's existing one, which every rule has and hides when there is nothing to fix, so the list keeps its layout. Only its label is new, and it says what the fix does (Add their reading order) rather than naming ActualText, which the rule's sentence explains.

## 69. The app icon redrawn as a signed page · _v0.42.0 (assets/formpdf_mark.svg; assets/icon_src/; ui/brand.ts MARK; public/favicon.svg, splash.html; src-tauri/icons/*)

The old mark (a page with a stepped-pixel slide over it) read as a glitch at small sizes and filled the whole canvas, so on macOS it sat larger than every other app. The new mark is a sibling of FormDeck's fanned deck: a portrait page in the family paint with a folded corner, text lines and a handwritten signature over a paper page behind it, on the same tile, glow and shadow. The macOS .icns uses the 824 px tile inside a 1024 canvas with a 100 px margin; .ico, the PNGs and the web icons stay full bleed as before. Sizes 64 px and below drop the lines and signature for a larger page with a title bar. The in-app mark is a filter-free 64-unit drawing that keeps the {p} id prefix. The tile shadow is its own layer under an unfiltered tile, because a filter on the tile made Chromium band the gradient. assets/icon_src/ regenerates every file (python3 gen.py, node render.mjs, python3 build.py). It arrived as a git bundle on feat/app-icon-redesign; it was landed on main by hand, the assets copied and brand.ts, splash.html and this entry re-made against the live files, not by fetching or merging the bundle.

## 70. Agent access select, agents seen, Claude Code settings and a dock that opens on the right tab · _v0.42.0 (app.ts, ui/app-dialogs.ts, ui/terminal-dock.ts, styles/app-dialogs.css)

The Preferences Agents section and the Agents dialog replace their checkbox with an Ask each time, Allowed or Blocked select over the engine's outsideAgents setting; the window still tells the engine it is allowing agents only when the choice is Allowed. Under the select, a list of agents seen (from /api/mcp/status) reuses the Network rows, patched in place by name, and three fields hold the Claude Code program, folder and first message the engine already reads; their placeholders show what the engine found, so empty means automatic. The dock remembers its last tab kind in fs-dock-last and, opened fresh with nothing in it, starts Claude Code when it is installed and a terminal when it is not, instead of Chat; an explicit last choice of Chat or shell is honoured. dock.terminal() focuses an open shell or starts one and dock.chat() shows Chat. The private chat pane field became chatPane so the public method could take the name.

## 71. Edit works the way an Acrobat user expects · _v0.42.0 (pdf/tools.ts first, enter, enterTab; pdf/workbench.ts setTab, edit toolbar, title bar, Edit and Window menus; tools/content.ts; styles/tools.css)

An Acrobat power user could not edit at all: the Edit tab ran setTool('select'), which cancelled the content tool, so the page was dead; the tool that did work was the seventh section of the pane; text had no outline; and Esc saved. Now a tool can ask to mount first in its pane (first) and to be entered when its tab opens (enter, called by enterTab from setTab and from the toolbar's Select). The content tool uses both, so the Edit tab opens on Text and pictures with every text block and picture outlined, a solid outline and an I-beam or move cursor under the pointer (computed once per frame, repainting only the two pages involved), and a single click on text opens the editor with the caret where the click landed (caretRangeFromPoint, which WebKit and Chromium both have). A drag still moves the box. Opening the editor runs inside ctx.run, so the delayed busy indicator covers the page render it waits for, and an editor that failed to open clears its state. Esc now discards the typing and leaves the box selected; Ctrl or Cmd+Enter, a click outside the box (page, side list, tabs, status bar) or any tool change keeps it. A click while the editor is still opening is ignored instead of saving an empty editor. setMode assigns mode after useTool, because useTool cancels the previous tool and that cancel set mode back to idle. The edit toolbar carries Edit, Add text and Add picture as labelled buttons that run their commands (data-cmd). The title bar's agent button opens Claude Code in the dock and a new Terminal button toggles the dock; the Agents dialog stays under Help. The Edit menu lists the edit commands and the Window menu the dock commands.

## 72. The editor draws in the PDF's font, and only the pages in view are read · _v0.43.0 (tools/richtext.ts docFace, EditorOpen.face, place; tools/content.ts editText, layer paint, reload, rendered, hoverAt)

When the paragraph's font is usable (font.orig), editText asks docFace for a CSS family before opening: a FontFace over the engine's webfont route, registered once per document and font with a weight range of 100 to 900 so a bold run in a bold font is not bolded twice, or, when the engine has no program (the standard 14), the installed match (Helvetica, Times, Courier stacks). The face goes first in the editor's font-family with the kit family after it, which is what the engine does for a letter the subset lacks, and it applies only while the family is unchanged, so choosing another family in the panel drops it. The editor box is 0.3 em wider than the paragraph: TeX and other PDFs place words by offsets rather than spaces, so the same line in the browser can be a hair wider and would wrap; the width only affects the screen, as the engine lays the text out in its own box. Entering Edit used to repaint every page's layer and each paint asked for its page, so a 33-page TeX document sent one items and one paths request for all pages and drew nothing for over ten seconds. Now a paint asks only for the current page and its neighbours, a page asks when pdf.js renders it, and hovering a page asks for it, so outlines appear in under a second at any length.

## 73. The workbench shell follows formdeck · _v0.43.0 (styles/tokens.css --text-muted, --fs-tabs-h, --fs-options-h; styles/pdf.css .fs-pdfwb-tools, tabs, sets, .fs-ws-btn, .fs-pdfwb-sec-title; tools/content.ts section)

formpdf's chrome is formdeck 0.14.0's with the prefix changed (fd- to fs-): tokens, buttons, menus, dialogs, home and cards already match, so this pass closes the gaps a person sees rather than restyling. Twelve tabs and the tools of the open tab shared one 44 px row, which read as one long unlabelled strip; the options area is now formdeck's ribbon head without the ribbon body: a 32 px row of flat tabs with the 2 px accent underline on the open one (::before, because ::after is the tab's change dot) and the Workspace button at its right end, over a 44 px row with that tab's tools. The ribbon body (96 px of groups) was not taken: height is page area in a PDF reader. Section titles in the panel are formdeck's 40 px panel head on --group-head, and --text-muted is formdeck's #8a8a8b (formpdf had a darker #717072 that read as disabled). The Text and pictures section loses its own Select, Add text and Add picture control, which duplicated the Edit toolbar and was one of the two Selects a person had to tell apart.

## 74. Rotated pages checked, a zoom jump after editing, and two more formdeck details · _v0.44.0 (pdf/viewer.ts load sameSizes; styles/pdf.css .fs-pdfwb-center, .fs-pdfwb-sidehead .fs-seg)

The audit suspected the editor's cover patch misaligned on /Rotate 90 and 270 pages. It does not: on a three-page test (0, 90, 270) the outlines sit on the turned text, the editor and its cover open over it, the caret lands at the click and the edit is saved turned. What the probe found instead: with Fit page chosen on a portrait page and a landscape page in view, saving an edit reloaded the PDF and re-fitted to the landscape page, so the zoom jumped from 64 to 78 percent under the person's pointer. A reload that keeps the view now re-fits only when a page's size or rotation changed (sameSizes, compared before setSizes); otherwise the zoom and scroll position stay exactly as they were. From formdeck: the pasteboard carries formdeck's dotted stage grid (--grid-color dots every 22 px), and the page list's Pages and Bookmarks switch reads as formdeck's raised title chip rather than a filled segmented control. The Comment toolbar selects were already formdeck dropdowns (ui/dropdown.ts enhances every select it sees), and the panel resizers were left as they are because the bottom-docked panel turns the same splitter horizontal.

## 75. The panel shows one section at a time, and the page list loses its gaps · _v0.45.0 (pdf/sections.ts; pdf/panels.ts show; pdf/workbench.ts compare and stamps; tools/spell.ts; tools/content.ts sync; styles/pdf.css .fs-sec-*, .fs-pdf-thumb*)

Every tab's pane stacked all its sections, so the Edit pane was seven sections long and a person scrolled to find Watermark under Header and footer. As in formdeck's panel groups, each pane now leads with a sticky row of chips, one per section, and shows only the chosen one; the choice is kept per tab (localStorage fs-pdf-sections, guarded). SectionChips only adds a class (is-sec-off) to the other sections, so no section is rebuilt or moved and every tool's listeners keep working; it watches for sections added later (late tools), for workspace changes (is-ws-off) and for floating sections (is-ws-float, which stay visible and leave the chip row). The section titles are hidden while chips name them, and the float button moves to the end of the chip row and clicks the hidden one of the active section. Code that jumps to a part of the panel fires a bubbling fs-reveal event (reveal()) and the section holding it becomes the chosen one: Compare, Stamps and Check spelling do, and the content tool reveals Text and pictures whenever text is selected, being edited or added, so the format controls are never hidden behind another chip. A pane with one section shows no chips. The page list's buttons were a fixed 176 px with the number at the bottom, so a landscape page left a tall empty band under it; each is now a two-column row, number top left beside its page, as tall as the page, with the DOM unchanged (CSS grid placement) because Thumbs reads the box as the first child.

## 76. Bookmarks can be added, renamed, moved and deleted · _v0.46.0 (pdf/workbench.ts outline toolbar, renderOutline, markOutline, outlineOp; styles/pdf.css .fs-pdfwb-oltools, .fs-pdfwb-ollist, .fs-pdfwb-ol.is-sel)

The Bookmarks list was read only. It now has a toolbar above a separate list container (patchList moves keyed children before the first child, so the toolbar cannot share the container): add a bookmark for the page in view (after the selected one, or at the end), rename, point the selected one at the page in view, move up or down, out or in a level, delete. Clicking a bookmark selects it and still goes to its page; bookmarks with no page can now be selected too. Each button sends one edit_outline op and commits a version, so Undo reverses it. The list is rebuilt from the engine after every commit, so the selection is kept by title, resolved to the nearest bookmark with that title, and follows a bookmark wherever a move put it; it resets when another document opens. Names come from the workbench's input bar, the same one used for passwords.

## 77. Squiggly, polygon, connected lines and cloud comment tools · _v0.47.0 (pdf/annotate.ts POLY_TOOLS, cloudPath, squigglePts, polyKey, drawDraft; pdf/workbench.ts comment toolbar, HINTS, keys g y c w)

Acrobat's comment toolbar has a squiggly underline and the polygon, connected-lines and cloud drawing tools; formpdf had none. Squiggly is a fourth text markup (it rides fromSelection like underline) drawn as a zigzag polyline under each rect, with the same amplitude and stroke the engine uses, so the window and the saved appearance match. The three point tools build a session on the first click and add a vertex per click instead of per drag; the pointer is not captured, so moving draws a rubber band from the last vertex (drawDraft, split out of moveTo so Backspace can redraw without a pointer event). Clicking within 8 screen px of the first point closes a polygon or cloud, double-click or Enter finishes, Backspace removes the last vertex, Esc drops the shape and keeps the tool; pointerdown detail is 0 in Chromium, so double-click is caught by the host's dblclick listener rather than e.detail. While fewer than three vertices exist a polygon or cloud draft renders as a polyline, and finish refuses a closed shape that never reached three. cloudPath is the engine's cloud_arcs in SVG: one cubic bump per edge segment of about 2r (r = 3 x width, at least 4), pushed outward by the signed area so the scallops face out whichever way the person clicked. Width changes apply to the three kinds; fill is accepted from agents only, since the toolbar has no fill control yet.

## 78. Callout tool · _v0.48.0 (pdf/annotate.ts calloutLeg, calloutSvg, upright at, draftAnnot callout, Move.tip; pdf/workbench.ts comment toolbar, key O)

Acrobat's Callout is a text box with a bent leader ending in an arrow at the spot it explains. Press marks the arrow tip and the drag places the box: its near edge goes at the release point, centred on it vertically, on whichever side of the tip the pointer ended; a plain click puts the box 36 pt up and right of the tip (below if there is no room). The box is 180 pt by one line of the current text size and is clamped to the page, then the text editor opens as for a text box, and an empty callout is removed when editing ends. calloutLeg is the engine's callout_leg: the leader leaves the middle of the box side facing the tip and bends after at most 18 pt, so the window shows what the saved /CL draws. The node is the bounds of box and tip together; the text sits in the usual upright div, placed at the box centre through new left and top arguments to upright(), so editing, rotation and the is-editing swap work as for freetext. With the Select tool, pressing within 10 screen px of the tip of a callout moves only the tip (the node is repainted from a copy of the annotation while dragging, one update on release, undoable as Move callout arrow); pressing anywhere else moves the whole callout. There is no resize handle yet because the handle sits on the node corner, which is not the box corner.

## 79. Chat follows the agent; editor keeps a list's start number · _v0.48.1 (ui/chat-pane.ts follow, track, scroll; tools/richtext.ts Para.start, parasHtml, readParas)

The recipe recordings showed the Chat log stuck on the first three tool calls while the page kept changing: scroll() decided whether to follow after appending, so any entry taller than the 80 px slack (the person's own long prompt, a render_pages contact sheet) put the log "away from the bottom" and following stopped for the rest of the turn. Following is now a flag set when the person sends a message and re-read only after the person scrolls (wheel, pointer drag on the scrollbar, keys), so content growth never turns it off; when it is on, every append, every late image load in the log (a capture load listener) and a dock resize scroll to the end. A person who scrolls up to read stays put until they scroll back down. The rich-text editor carries a number paragraph's start as data-start and a counter-set on that paragraph (counter-set applies after the counter-increment, so the paragraph shows exactly start), and reads it back, so editing an agent's continued list in the window does not renumber it (backend 93).

## 80. Save, Save As and every export go through a real save dialog · _v0.50.0 (pdf/api.ts chooseSave, writeTo, deliver, Deliverable, Quiet, fetchBlob; pdf/workbench.ts save, saveTo, deliver; pdf/panels.ts later; tools/exports.ts, tools/xfdf.ts; src-tauri/capabilities dialog:allow-save)

Save in the desktop app asked for a typed path in the bar, and in the browser every save and export was a download into the browser's folder. chooseSave now asks where first: in Tauri through the dialog plugin's save command (the plugin was already compiled in; the capability gains dialog:allow-save), in Chromium through showSaveFilePicker with the file type as the filter, and elsewhere it falls back to a download; a cancelled dialog returns null and nothing is written. The target is chosen before any work because the browser picker needs the click's transient activation, which a slow conversion would use up; so deliver also takes a producer, and the Convert pane's Word, PowerPoint and page-image exports, Save as web page, rich text and Excel, and the XFDF export now pick first and convert after, inside the same busy indicator (later; a failure the busy wrapper already reported throws Quiet so it is not toasted twice). Exports that still convert first (print, accessibility report, attachments, plugins, the assistant's deck) fall back to a download in a browser if the activation has expired; in the desktop app they always get the dialog. Save writes to the file the document was opened from in the desktop app, or to the place chosen by the last Save As (a path or a picker handle, kept per document key), and asks only when there is neither; Save As (Shift+Mod+S, File menu) always asks. In Tauri the chosen path goes to /pdf/{id}/save, which records it, so the next Save goes there too.

## 81. Preview, and zips on drop · _v0.50.0 (pdf/preview.ts; pdf/unzip.ts; pdf/workbench.ts preview, dropped; ui/home.ts dropped; pdf/create.ts addZipped; styles/pdf.css .fs-preview)

Preview (Alt+Mod+P, File menu) flushes pending edits and shows the exact bytes Save would write, page by page, in a dialog with the page count, paper size and file size, and Actual size, Print, Save As and Close. Every page slot is sized from its viewport before anything renders (aspect-ratio from --w and --h), so pages paint into reserved space as they scroll near (an IntersectionObserver with a 600 px margin renders each once, with the print intent so form fields and annotations appear as printed); closing destroys the document and empties the list. Dropped zips are read in the page: the central directory gives each entry, stored entries are sliced and deflated ones go through DecompressionStream deflate-raw, so there is no dependency and nothing is uploaded; PDFs, pictures and Office files are kept in archive order, __MACOSX and hidden files are skipped, a zip inside a zip is opened one level deep, and encrypted entries, zip64 archives and more than 1 GB unpacked are refused with a reason. The window, Home and the Create dialog (drop and Add files) all expand zips first and then route as before; dropping several PDFs now opens Combine instead of opening only the first.

## 82. Drops reach the page in the desktop app, anywhere in the window; View only · _v0.51.0 (src-tauri/src/main.rs main window; app.ts window drop; ui/home.ts dropped, View PDF; pdf/workbench.ts setViewer, viewing, VIEWER_KEY; styles/pdf.css .is-viewer, .fs-pdfwb-viewbtn)

The person dropped a PDF on Home in the desktop app and nothing happened. Tauri 2 webviews have a native drag and drop handler on by default, and while it is on the page never receives HTML drop events with files; v0.50.0's checks dispatched synthetic drop events in a browser, which that handler never sees, so they passed. The main window is now built with disable_drag_drop_handler, so Finder and Explorer drops arrive in the page as File objects and go through the same routing as the browser (PDF, pictures, Office files, zips). A dropped file has no path, so the first Save asks where. The window itself now accepts drops too: a drop that no region handled (title bar, margins, an empty strip of Home) goes to the open document or to Home, instead of the browser navigating to the file. View only (title bar toggle, View menu, Alt+Mod+V, and View PDF on Home, which opens straight into it) is the reader: the tool rows, the right panel, undo, redo, Claude and the terminal are hidden, the side strip, pages, zoom, page box, find, print, save and close stay, comments cannot be grabbed (the annotation layer takes no pointer events, text selection still works), Delete does nothing, and the status line says how to leave. Choosing any other tab (from a menu, a command or an agent) leaves it, so nothing is unreachable. The choice is remembered (fs-pdf-viewer) so the next PDF opens the same way.

## 83. The formvis splash and concealed reveal; the owner's icon in the page · _v0.52.0 (public/splash.html; ui/dom.ts revealApp; app.ts startApp; index.html; ui/brand.ts brandMark; ui/home.ts .fs-home-drag; pdf/workbench.ts title bar; styles/shell.css has-overlay-titlebar; src-tauri/src/reveal.rs, traffic_lights.rs, main.rs, tauri.conf.json, capabilities/default.json)

The desktop app now opens as formvis does: a 360 by 200 transparent splash card (rounded natively to 16 px on macOS, since the web view paints a square behind a CSS radius alone) with the app icon, Starting formpdf and a bar that fills over 2.6 s. The main window is built concealed (hidden elsewhere; on macOS on screen at alpha 0 and ignoring the mouse, because a hidden web view stops animation frames) and is shown at the later of 2.6 s from launch and the page's app_ready, with a 20 s fallback; the splash no longer closes when the window is built, only an engine or build failure closes it early. revealApp keeps its two frames to body.app-ready and adds one more frame before invoking app_ready in the desktop shell; startApp waits for the font faces or 2.5 s and calls it once. The page is a remote 127.0.0.1 origin, so app_ready and set_window_title have allow permissions of their own, next to start-dragging and toggle-maximize for the new drag regions. On macOS the window has an overlay title bar and traffic_lights.rs centres the lights in a 38 px row; index.html adds has-overlay-titlebar before first paint (macOS inside the desktop app only), which makes the workbench title bar 38 px with 78 px reserved on its left, and gives Home a 38 px drag strip (fs-home-drag) with its nav and main column pushed 44 px down so the lights do not sit on the brand. The splash hook is formpdfSplashDone, named in splash.html and reveal.rs. brandMark drew the old vector mark, a different picture from the owner's icon, so it is now an img of /formpdf-logo.png (preloaded, width and height reserved) and the MARK constant is gone.

## 84. The in-window menus are also the macOS menu bar · _v0.53.0 (ui/native-menu.ts NativeMenus; pdf/workbench.ts menus, pdf-menus-in-window, syncChrome; styles/shell.css has-native-menus; src-tauri/src/text_edit.rs, main.rs, build.rs, capabilities/default.json)

In the desktop app on macOS the workbench's menus are also the system menu bar, built from the same MenuDef list and command registry as MenuBar, so labels, order, submenus and keys cannot differ. The @tauri-apps/api/menu import is dynamic, so the web build never loads it; the app submenu is hand built (About formpdf, Preferences on pdf-preferences with Mod+comma, Hide, Quit); a build that fails leaves the in-window bar in place, because has-native-menus (which hides it) is added only after one succeeds. The menus belong to the workbench, which is built once at start and stays alive under Home, so the menu bar exists on Home too. Enabled, ticked and label states refresh 150 ms after a change (syncChrome and window pointer, key and focus events), and the bar is rebuilt when the workspaces list, the late tools or the language change. Undo and Redo hold Cmd+Z and Shift+Cmd+Z, which would be taken from a focused text field (the find box, the page box), so while one has focus the item calls the shell's text_edit, which sends the standard AppKit action to the web view. The Edit list has no Cut, Copy, Paste or Select All commands, and a custom menu bar replaces Tauri's default Edit menu, which would leave Cmd+C and Cmd+V dead in every field and in the viewer's text selection; so the native Edit menu ends with the system's own Cut, Copy, Paste and Select All items, the one place it differs from the window. The comma, period and slash now convert to accelerators so Preferences shows Cmd+comma; a combination the menu library rejects is rebuilt without its key. View > Menus in Window (formpdf.menusInWindow) applies at the next start. With the in-window bar gone, the document name and the action buttons are pinned to their own grid columns, or they would slide into the bar's flexible column. objc2 was already a macOS dependency and text_edit.rs uses only its runtime, so no feature was added.

## 85. View > Custom Title Bar: caption buttons on Windows and Linux · _v0.53.0 (ui/caption-buttons.ts CaptionButtons; ui/icons.ts capMin, capMax, capRestore; pdf/workbench.ts captions, pdf-custom-title-bar; app.ts; styles/shell.css .fs-caption; src-tauri/capabilities/default.json)

Off by default (formpdf.customTitleBar); on, the system frame is taken off with setDecorations(false) and Minimize, Maximize or Restore and Close sit at the right end of the workbench title bar. Home has no title bar of its own on these systems, and a frameless window with no controls on Home would trap the person, so Home's existing drag strip (fs-home-drag, until now macOS only) shows at the title bar height while the option is on, carries a second set of the same buttons, and its nav and main column move down to clear it, as the macOS overlay does; one instance drives both sets (add), and the Maximize icon is swapped in each only when the window's state changes. The window's Close is titled Close window because the workbench already has a Close that closes the PDF. Drag and double-click on empty bar space are the title bar's own data-tauri-drag-region, whose Tauri handler starts the drag and toggles maximize; formvis's pointer and double-click handlers are not copied, since a second handler would toggle maximize twice and cancel itself. The menu bar and the document name get the attribute too, as Tauri acts only on the element that carries it. Close goes through the window's close request. The glyphs are filled paths in the table's Material style. The window permissions are added to the capability beside start-dragging and toggle-maximize. The toggle is in View and the command palette; on Home only the palette reaches it, since the workbench menus are hidden there.

## 86. The family's 28 themes · _v0.53.0 (ui/themes.ts THEMES; index.html theme-boot PROFILES, LIGHT)

The theme choice is shared across the Form family (`nodemode_ui_settings`) and formvis offers 28 themes; formpdf had 15, so a theme picked in formvis such as Pro Dark or Soft Light fell back to Studio. The 13 missing profiles are added with formvis's values to both tables, which must stay equal. Checked in headless Chromium with the store set to pro-dark, soft-light and nineties: the right `--bg-primary` at the first script turn and after start, `theme-light` on the light ones.

## 87. The formvis Preferences dialog · _v0.54.0 (ui/app-dialogs.ts PreferencesDialog add, buildShell, drawWire; ui/icons.ts pf icons; styles/app-dialogs.css fs-prefs; styles/tokens.css --shadow-ink)

Preferences is the formvis shell: a floating rail of section tabs (collapse state in `formpdf.prefsRailCollapsed`), one scrolling pane of foldable cards, a scroll spy, and an SVG wire and port from the active tab to the header, built once and patched in place on show. The old flat list keeps every row, class and engine setting; its groups carry `data-in` and are moved into the cards: Comments and stamps and Network to General, Units to Units & Rulers, Spelling to Type, Signing and Forms to File Handling, Plug-ins and Agents to Plugins, AI to AI, Language and Theme to Interface. General adds the read-only data folder (capabilities dataDir) and Reset All Preferences, which after a confirm clears the window's `formpdf.` and `fs-` localStorage keys and `nodemode_ui_settings`; settings kept by the engine (author, units, dictionary, AI provider, access) are not touched by it. The dialog opens focused on a rail tab so the pane does not scroll to a theme swatch. Workspace and Performance are not offered because there are no rows for them. New strings are English only until the next translation pass.

## 88. The formvis status bar structure · _v0.55.0 (ui/status.ts StatusInfo add; pdf/workbench.ts SHELL footer, syncChrome, hint callers; styles/pdf.css fs-st block)

The workbench footer already had the page count and size, Working (behind delayedIndicator), the hint, the page box and the zoom field. It gains undo and redo at the left (the same data-a actions as the title bar, both disabled together from syncChrome), a fixed 196 px info readout that cycles on click (Shift reverses; page size, edits, file name; kept in `formpdf.statusInfo`) and the engine state from /api/health at the right of the hint. Every slot has a fixed width so cycling never reflows the bar. The hint goes through StatusInfo.setHint, which shows whole " · " segments only and carries the full text in the tooltip; the zoom field also restores on Escape and is never written while focused. formpdf's engine has no job list, so there is no jobs popup and no progress bar.

## 89. Names of formpdf's own · _v0.55.2 (pdf/workbench.ts TABS and the field toast; tools/access.ts CHECK_INTRO; ui/app-dialogs.ts the Scripts preference and the tab tip; automation/command-meta.ts pdf-tab-fill; ui/i18n tables)

The family IP plan approved on 2026-10-23 renamed the tab another vendor calls by a trademarked name to Fill Forms and Sign, describes the accessibility check as 32 PDF/UA and WCAG rules instead of a vendor's rules, and calls the form scripts the standard AcroForm functions (the names the PDF format gives them). The tab id `fill` and the command `pdf-tab-fill` keep their names. The five changed English strings were changed in place in all 23 tables with translations of formpdf's own words; several old translations were the vendor's own localized tab name. `python3 setup/i18n.py parity` reports the same counts before and after (46 missing and 10 stale per language were already there). Other mentions of the vendor that only say a format is compatible (XFDF import, date fields in other readers) stay.

## 90. The standard fonts' Liberation Sans from the engine · _v0.55.3 (pdf/viewer.ts ASSETS)

pdf.js ships Liberation Sans 1.07 in `standard_fonts/`, under Red Hat's licence, which is the GNU GPL v2 with font exceptions; the family keeps GPL files out of its bundles. ASSETS now globs only the Foxit `.pfb` files from pdf.js and takes `LiberationSans-*.ttf` from `backend/app/fonts`, the 2.1.5 release under the SIL OFL 1.1 that the engine already ships. The file names are the same, so ASSET_URL answers pdf.js's requests unchanged. Vite's `server.fs.allow: ['..']` already lets the dev server read the backend folder. Checked: tsc clean; the build's `dist/assets` holds the ten Foxit files and Liberation Sans whose name table reads Version 2.1.5.

## 91. Find marks are solid, and the reveal stays in the list · _v0.56.0 (pdf/panels.ts matchAreas, peekFrom, setPeek; pdf/annotate.ts paint; styles/pdf.css data-origin find, is-peek)

Marks made from the Find text to redact list used to draw as a see-through hatched overlay that left the words readable until Apply. A mark made from the list now carries `origin: 'find'`, the author name from Preferences (`by`, 'me' when none is set) and the key of its list row (`match`), and draws opaque black (`--redact-ink`), the way it will look once applied. Hand-drawn and file marks keep the hatched look. The extra fields are dropped in `pdfApi.redact` before the marks go to the engine. The owner asked that hovering one's own mark reveal the text under it; a reveal on the page would put the readable-until-Apply preview back, so it is in the list: hovering or focusing a find mark made by the current author gives its row a brand orange border and wash and scrolls the row into view inside the list (`block: nearest`, no reflow, the highlight is a border colour and inset shadow on a row that already has a border). The row already shows the matched text and its context. Nothing on the page shows text under a find mark: no tooltip, no overlay, no title with the words, and the mark's aria-label is the generic mark text. The author is the Preferences author name read at Find time; a mark made under another name does not highlight. See the Find to redact guardrails in CLAUDE.md.

## 92. Vite 8.3.5 clears the dev server's advisories · _v0.56.2 (package.json devDependencies.vite; package-lock.json)

Family rule from `FAMILY_DEV_PLAN.md` v0.4.x Phase 2b (formai_dev sidecar): every frontend installs with zero `npm audit` findings. Vite 8.3.0 carries a `launch-editor` with two command-injection advisories in the dev server (ledger FB-004); 8.3.5 clears them. Dev dependency only, nothing in the shipped bundle changed. Checked: `npm install` then `npm audit` reports 0 vulnerabilities, `npm run typecheck` passes, `vite build` succeeds, and the dev server starts as VITE v8.3.5, answers 200 on localhost and prints no Network address.

## 93. The splash page holds its stack in a fixed box · _v0.56.8 (public/splash.html .stack)

The splash is a separate document the desktop shell shows while the engine starts. Its body centres the logo, the line and the bar as three flex children, so while the page streams in under CPU and network throttling the logo is first painted alone, centred, and moves up 27.5px when the line and the bar arrive: a layout shift of 0.0001 that showed in roughly one of eight throttled loads (ledger FB-116, found by the window smoke F7). The three now sit in one `.stack` of fixed width (180px) and height (127px: 72 + 18 + 16 + 18 + 3), and the line has a fixed 16px height, so nothing moves when the rest arrives. Checked: a server that sends the page up to the line, waits one second and sends the rest reported a shift of 0.000105 before and 0 after; the throttled window smoke passes three runs in a row.

## 94. The Help dialog and the About metadata name NodeAgentc, Inc. and the licence · _v0.57.1 (ui/app-dialogs.ts HelpDialog; ui/native-menu.ts About; src-tauri/tauri.conf.json bundle)

The launch punch list (2026-11-03): the About of a downloaded app says NodeAgentc, Inc., not nodemode-ai, and lists the licence. formpdf's About is the macOS application menu's panel; on Windows and Linux the Help dialog's head is where the version shows. The head gains a second `fs-note` line under the version, "Copyright 2026 NodeAgentc, Inc." with the licence's name linking the LICENSE file on GitHub (`nodemode-dev/formpdf/blob/main/LICENSE`), and the menu's About item passes `copyright` and `license` with its name. The bundle names the publisher, carries the SPDX id in its copyright line as formMCP and formskills already did, and sets `license` and `licenseFile`; `src-tauri/Cargo.toml` `authors` is the company, which is the .deb's Maintainer. Checked here: the JSON parses and the em dash and emoji check passes; no desktop build was run.

## 95. README in the Form family template, merged with main · _v0.57.3 (README.md; version files)

README in the Form family template (Mackin's #6), merged with main. The README carries its version in the shields badge now, so the F4 version check (`backend/tests/conftest.py` VERSION_SITES) reads `<img alt="version X"` instead of the old `Version X ·` line. The branch keeps the compiled name FormPDF; main brings the About metadata, the publisher and the licence (#4) and the code of conduct, contributing and security policy (#3). One version, 0.57.3, everywhere the repo keeps it.

## 96. The splash page matches formvis's, byte for byte but the name · _v0.58.2 (public/splash.html)

Splash parity round: every Form desktop app carries formvis's splash card, its rounded corners and its reveal. formpdf's shell already had the same window settings (360x200, transparent, no shadow, hidden until round_splash), `macOSPrivateApi`, reveal.rs (2600 ms minimum, 220 ms bar finish, 20 s fallback, macOS alpha and mouse, 16 px corner mask), the capability and the `app_ready` call two frames after first content. The only difference was the page: `user-select: none` on the image and `draggable="false"` on it, neither in the reference. Both are removed so the page differs from formvis's only in the name, the icon file (formpdf-logo.png) and the done hook (`formpdfSplashDone`). Checked here: the page rendered at 360x200 on a transparent background in headless Chrome shows the rounded card with nothing square behind it; the desktop build was not run.

## 97. The Form extension host: Extensions tab, menu, palette, consent, sandboxed frames · _v0.59.0 (ext/host-bridge.ts vendored; ext/extensions.ts Extensions, extensionMenu, registerTool 'extensions-list'; pdf/workbench.ts TABS, menus, onView, refreshMenus, openTab; pdf/panels.ts Tab; live/agent.ts extensions-list, extension-command; app.ts; styles/extensions.css)

Form extensions round: every Form app loads extensions the same way (the Form Extension Contract, API 1, `/home/claude/ext/contract` at the time; the app's page is `docs/EXTENSIONS.md`). `ext/host-bridge.ts` is the kit's host file copied unchanged; adapt by wrapping, never edit it. Where things live and why:

- The panel is a tab. formpdf keeps its panels as one pane per tab, so the Extensions panel is a `registerTool` section in a new last tab, `extensions`, enabled without a PDF (the two `t === 'view'` checks gained `extensions`). Docked contributed panels are further `fs-pdfwb-sec` sections appended to the same pane (`data-section` `ext-{id}/{panel}`), titled with the extension's name, so `SectionChips` turns the pane into chips (Extensions, then one per open panel) like every other tab with several sections, and `reveal()` selects the panel's chip when it opens; the frame box has a fixed height (320 px until `ui.resize`). Dialog panels use `Dialog` (`PanelDialog`), removed from the overlay on close.
- The section is registered when `ext/extensions.ts` is imported, which `pdf/workbench.ts` does for `extensionMenu`, so it is mounted with the other tools in the workbench constructor, before first paint. Rows are filled with `patchList` after the first `/api/extensions` answer; the empty-state line stays hidden until that answer, so it never shows and then vanishes.
- Order: Manage in FormPortal, Reload Extensions and the folder path sit above the list, and rows keep the order they first appeared in (new ones go to the end, sorted by name only on the first load), so an extension that arrives by polling adds a row at the bottom and moves nothing on screen; sorted insertion measured CLS 0.017 under 4x CPU.
- Polling: every 2 s while the document has focus, `/api/extensions` is read and compared as JSON; only when it differs are rows patched, commands diffed (removed and re-added only when their label changed) and frames of removed or re-versioned extensions closed. Reload Extensions also re-mounts open development frames in their box, which is how form.ext's edits show.
- Menu: `Extensions` sits between Tools and Window with function items (`extensionMenu()`), so the in-window menu reads it on open; `refreshMenus()` rebuilds the native macOS menu when the command set changes. Contributed commands are ordinary `Commands` (`ext-{id}-{command}`, group Extensions), so the palette, shortcuts editor and the agent catalogue see them; `app.run` refuses `ext-` ids so one extension cannot drive another.
- `document.apply` runs inside `ctx.run` (busy indicator) and calls `ctx.flush()` first, then the engine's `/api/extensions/apply` chains every op on one version, and one `ctx.commit` lands the result: one history state, one Undo. Errors are caught inside the `run` callback so `run` does not toast them; the extension gets -32004 with the engine's message instead.
- `document.changed` is sent from the tool's `sync` (called by `syncChrome`) when the version id, page count or dirty flag changes; `selection.changed` from the workbench's `onView` hook (page change in `onPage`, end of `setTab`). Both only while a panel frame is open.
- Theme: the contract tokens are read from the computed `:root` (`--bg-primary` to `--bg`, `--bg-secondary` to `--panel`, `--text-secondary` to `--muted`), and `nm:ui-settings-changed` sends `ext.theme` a frame later, after `applyTheme` wrote the variables.
- `net.fetch` is left out (-32003): the window does not reach the network for documents. `files.save` uses `chooseSave` and `writeTo` (the desktop save dialog or the browser save picker); when `chooseSave` falls back to a download (no picker, or the picker failed), the contract asks the host to confirm the name in its own dialog first, so `promptName('Save in your Downloads folder as')` runs before the download and Cancel answers -32002. `files.open` goes through a plain file input.
- Panels open through the kit's `host.open()` (consent, then mount), so no frame exists while the consent dialog is up; the dock section is appended only after Allow, and a second open of the same panel during the dialog reuses the first. A dialog panel asks before its `PanelDialog` is built. Not Now rejects `openPanel` with -32001; the row button swallows that rejection (the person chose it), commands and agents report it.
- Strings an extension or agent sees (errors) and the command descriptions for agents are in `automation/command-meta.ts` where possible, which `setup/i18n.py` skips; the rest got translations in all tables.

Checked here: see the sidecar `ext-host/TEST_PLAN.md` for the run.

## 98. The three demos open inside the app · _v0.60.0 (demos/catalog.ts DEMOS, seedLoanMarks; ui/home.ts Demos section; app.ts openDemo, demo-* commands; pdf/workbench.ts DemoOpen, openDemo, Help menu; automation/command-meta.ts; ui/menu.ts data-cmd, data-menu; styles/pdf.css .fs-home-demo-art; scripts/demo-media.py; public/demos/)

The owner's rule for the family: every demo opens from inside the installed app, as formwav 2.26.0 does. formpdf's three demos (`demo/` pages and search, `demos/sign` annotate, fill and sign, `demos/protect` redact, compare, convert) were standalone browser pages the desktop app could not reach.

- What opens: each demo's first document, the one its browser page opens on, in the real workbench and the tab the page starts on (View, Fill Forms and Sign, Protect). The sign demo also gets its four starting comments (highlight, note, underline, squiggle) from `seedLoanMarks`, which moved out of `demos/sign/src/app.ts` into `demos/catalog.ts`; the browser page imports it from there, so both build the same marks from the same anchors. The protect demo reveals Find text to redact and runs it for email addresses, as the browser page does on load. The library extras of the browser pages (the Apollo 11 excerpts, the earlier report draft) are not shipped: Open PDF covers them and they would add 2.3 MB to the app.
- New and unsaved: the PDF goes through `pdfApi.open` like a picked file, so the engine makes a working copy and the source in `dist/demos/` is never written; it has no path, so Save asks where. `savedId = ''` after `adopt` marks it unsaved, as `startCreate` does, and the open runs inside `guard`, so a PDF with unsaved changes gets the usual Save, Discard, Cancel bar first.
- Media: `scripts/demo-media.py` decodes the PDFs from the demos' base64 packs into `frontend/public/demos/<id>/` (and the sign pack's anchors into `marks.json`), which Vite copies into `dist` and the desktop app embeds. Nothing is copied by hand; rerun it when a demo's pack changes. `NOTICE.md` has a row for the shipped files.
- Home: a Demos section under Recent PDFs, one `fs-card` per demo with an inline SVG drawing (token colours through classes in `pdf.css`, no picture to load, so the cards paint with the page and nothing shifts). Cards are found by `data-demo`, the section by `data-home-demos`.
- Help menu and agents: `demo-pages`, `demo-sign`, `demo-protect` are workbench commands added in `app.ts` (like the dock commands), listed in the Help menu between Keyboard shortcuts and Agents, so the native macOS menu, the palette, `/api/commands` and `run_command` all get them. `refreshMenus()` rebuilds the native menu after they are added. Menu items now carry `data-cmd` and menu buttons `data-menu` so tests find them without visible text.
- Strings: the section title, the three titles and lines, `Demo: {0}`, and the two toasts have entries in every table.

## 99. The PDF page's own stacking values come from tokens · _v0.60.1 (styles/pdf.css, styles/tokens.css --z-page-layer, --z-page-pop)

Five raw `z-index` numbers in `pdf.css` (the text layer and its end marker at 0, the text layer spans and the signature pad canvas at 1, the note popup at 2) sat outside `tokens.css`, which is meant to be the only z-index source. They now read `--z-base` (0, existing), and two new tokens with the same numbers, `--z-page-layer` (1) and `--z-page-pop` (2), so every computed stacking value is unchanged.

Checked: `tsc --noEmit`. Not verified in a browser.

## 100. Redaction marks follow their pages or are removed with a notice · _v0.60.2 (pdf/workbench.ts State.layout, layoutSeq, commit, travel, moveAreas, applyOrganize; pdf/panels.ts Ctx.commit moves; pdf/plugins.ts, ext/extensions.ts, tools/lists.ts)

kind: fix · logged: v0.60.2 · 2026-11-10

Marks drawn on Protect and not yet applied kept their page number when the pages changed under them: delete page 2 in Organize, apply, then Apply redactions, and the mark made on page 5 redacted what had become page 5 (the old page 6) while the marked name stayed in the file. The same happened after an agent turn that moved pages and after Undo or Redo across a page change. Every history state now carries a page layout number. A commit keeps the layout only when it comes from the window's own tools and every page keeps its size and turn; Organize passes the old-to-new page map, so its marks move with their pages (to every copy of a duplicated page) and marks on deleted pages are dropped; agent turns, plugins, action lists and extensions (`ctx.commit(res, label, true)`) and any change in page count or size start a new layout and drop the marks. Undo and Redo to a state of another layout drop them too. Whenever a mark is dropped a toast says so, so nothing is ever applied to a page it was not drawn on. Comments staged before an agent turn are not remapped (they are still only trimmed to the page count). Checked: `tsc --noEmit`; not run in a browser.

## 101. Save applies staged page changes and refuses while redaction marks wait · _v0.60.2 (pdf/workbench.ts save, guard, close)

kind: fix · logged: v0.60.2 · 2026-11-10

`dirty()` counts staged Organize changes and unapplied redaction marks, so Close and Open offered Save, but `save()` only ran `flush()` (comments, field values, new fields). The file was written without the page changes, then the close or the next open threw them away with no message; Ctrl+S did the same. `save()` now applies staged page changes (`applyOrganize`) after the save target is chosen and stops if they could not be applied, and it refuses with "Apply or clear the redaction marks first." while marks are pending: applying a redaction is permanent and is never done on the person's behalf. The Save choice on the Close and Open bars only goes on when the save leaves nothing unsaved. Checked: `tsc --noEmit`; not run in a browser.

## 102. Date fields read the day and month in the field's own order · _v0.60.2 (pdf/formcalc.ts dateFormat)

kind: fix · logged: v0.60.2 · 2026-11-10

`dateFormat` always read the first number of a typed date as the month and let `new Date` roll impossible values over, so with `AFDate_FormatEx("dd/mm/yyyy")`, formpdf's own default for new Date fields, 03/04/2024 showed as 04/03/2024 and 25/12/2024 as 12/01/2026 while the stored value stayed as typed. The order now comes from the format (day first when its `d` comes before its `m`), and a date whose month or day does not exist (31/02/2024, 2024-02-31) is shown as typed instead of rolled over. Checked: the function copied into node gives 25/12/2024 and 03/04/2024 for dd/mm/yyyy, 12/25/2024 for mm/dd/yyyy, Dec 25, 2024 for mmm d, yyyy, and leaves 31/02/2024 and 25/12/2024 under mm/dd/yyyy unchanged; `tsc --noEmit`.

## 103. Structure tag names and scanner names are escaped in their option lists · _v0.60.2 (tools/access.ts syncOrder; pdf/scan.ts setOptions)

kind: fix · logged: v0.60.2 · 2026-11-10

Both lists built `<option>` markup by concatenation and set `innerHTML` without `escapeHtml`, unlike every other list in the area. A structure element type comes from the file (any bytes fit in a PDF name through `#xx`) and a scanner's name and model come from mDNS on the local network, so a crafted file or device could break out of the value attribute or, with Chromium's relaxed select parser, create elements with handlers in the app window. Both builders now escape the value and the text before they are joined; the markup is still compared and written only when it changes, so nothing else is rebuilt. Checked: `tsc --noEmit`; not run in a browser.

## 104. Preflight as you work stops after a failure on a version · _v0.60.2 (tools/print.ts pfFailed, scheduleAuto, autoRun, runPf, profile change)

kind: fix · logged: v0.60.2 · 2026-11-10

When the engine's preflight raised on a document, `autoRun` caught the error with a no-op, and `scheduleAuto` (called right after and from every `sync`) saw the version still unchecked and sent another whole-document preflight 900 ms later, for as long as the document stayed open, keeping the engine busy for every other action. A failed version id is now remembered in `pfFailed` and `scheduleAuto` skips it; a new version, a profile change or pressing Run clears it, so the check is tried again only when something changed or the person asks. Checked: `tsc --noEmit`; the network panel check against a failing engine was not run.

## 105. Dialogs, menus and dropdowns sit above the agent dock in the workbench · _v0.60.2 (styles/dock.css #overlay-root)

kind: fix · logged: v0.60.2 · 2026-11-10

Every dialog, menu and dropdown mounts in `#overlay-root`, which is fixed at `--z-menu` (200) and so is a stacking context: their own `--z-modal` and `--z-context` only count inside it. The dock is a sibling at `--z-dock` (950), so with the dock open in the workbench it covered the bottom of dialogs and menus (the Consent dialog's Allow and Not now in a window about 800 px high) and stayed clickable under a modal; entry 36 meant it to sit below dialogs. On Home the root is already raised to `--z-home-modal`. While the dock is open and Home is not shown, the overlay root now takes `--z-modal` (1000), so dialogs, menus and their scrims cover the dock. The workbench inside the root already ends at `bottom: var(--fs-dock-h)`, so it does not overlap the dock, except the dock's 6 px resize strip, which starts 3 px above the dock: its upper half is now under the workbench's bottom edge and the strip is grabbed by its lower 3 px. Checked: no raw `z-index` added (token only); not run in a browser.

## 106. Comma-decimal numbers with a thousands dot read at their value · _v0.60.2 (pdf/formcalc.ts num)

kind: fix · logged: v0.60.2 · 2026-11-10

`num` only took a trailing `,dd` as the decimal part when the string had no `.` followed by a digit, which is exactly the thousands separator of the `1.234,56` style that `numberFormat` itself writes (sepStyle 2), so `1.234,56` read as 1.23456 and a SUM showed 1.23. The comma is now the decimal mark when it is the last separator and one or two digits follow it. Checked in node with the function copied: `1.234,56` 1234.56, `1,234.56` 1234.56, `12,5` 12.5, `1.234.567,8` 1234567.8, `1,234` 1234, `(1.000,5)` -1000.5; `tsc --noEmit`.

## 107. Read-only multi-line and choice fields cannot be typed into on Fill Forms · _v0.60.2 (pdf/fill.ts Fields.create)

kind: fix · logged: v0.60.2 · 2026-11-10

`create` disabled a ReadOnly field only when its control was an `<input>`, so a read-only multi-line field (a `<textarea>`) or dropdown (a `<select>`) stayed editable and its new value was staged and sent to the engine on Apply or Save. All three control kinds are now disabled for a ReadOnly field. Checked: `tsc --noEmit`; not run with a read-only form in a browser.

## 108. Page-box edge drags and arrow nudges follow the screen on turned pages · _v0.60.2 (tools/boxes.ts bindEdges pointermove; tools/content.ts nudge)

kind: fix · logged: v0.60.2 · 2026-11-10

Tool layers live in `.fs-pdf-space`, which is in unturned page space and turned by CSS (`data-main-rotation`). Dragging a page-box edge took the raw screen movement as page movement, and the arrow keys in Select added their step in page space, so on a page turned 90 degrees (by /Rotate or Rotate view) the east handle, drawn at the bottom, did not follow a downward drag and ArrowRight moved the selection down on screen. Both now turn the screen step into page space first with the same mapping `Viewer.toPage` uses (90: x = screen y, y = minus screen x; 180: both negated; 270: x = minus screen y, y = screen x), per page from `viewer.total`. Checked: the mapping compared in node against `toPage` deltas for 0, 90, 180 and 270; `tsc --noEmit`; not run on a turned page in a browser.

## 109. Escapes in form-script strings are decoded · _v0.60.2 (pdf/formcalc.ts call)

kind: fix · logged: v0.60.2 · 2026-11-10

The string scanner in `call` dropped a backslash and kept the next character as it was, so `AFNumber_Format(2, 0, 0, 0, "€ ", true)`, the escape form authoring tools write for a non-ASCII currency, gave the currency `u20AC ` and 5 showed as `u20AC 5.00`. `\uXXXX` with four hex digits is now decoded, `\n`, `\t` and `\r` become their characters, and any other escaped character (quotes, backslash) is kept as itself, as before. Checked: the module compiled in scratch gives the arguments `[2,0,0,0,"€ ",true]` and `€ 5.00` for that script, and `a\"b`, `x\\y`, `l\nm` decode to `a"b`, `x\y` and a newline; `tsc --noEmit`.

## 110. Read aloud joins words hyphenated across a line break · _v0.60.2 (pdf/reading.ts chunks)

kind: fix · logged: v0.60.2 · 2026-11-10

The de-hyphenation branch in `chunks` runs on the space that a line break became, but it checked `text[i - 1]` for the newline, which at that point is the hyphen itself, so it never ran: `exam-` at a line end and `ple` on the next line were read as "exam ple" and the highlight split. It now checks `text[i]`, the line break being turned into a space. A hyphen before a capital, or one not at a line end, is kept as before. Checked: `chunks` copied into node gives `example text.` for `exam-\nple text.`, and keeps `well- Known` and `a - b.`; `tsc --noEmit`.

## 111. A calibrated measuring scale stays with its PDF · _v0.60.2 (tools/measure.ts recall)

kind: fix · logged: v0.60.2 · 2026-11-10

`recall` runs when a different PDF is shown and only assigned the scale when that PDF had one stored, so a scale calibrated on drawing A (1 pt = 0.5 m) carried over to drawing B and B was measured with it. When the PDF has no stored scale, the unit the person picked is kept but the factor goes back to that unit's true size, the calibrated flag is cleared and any half-drawn calibration line is dropped. Checked: `tsc --noEmit`; not run in a browser.

## 112. HTML, RTF and Excel export and Extract selected include staged edits · _v0.60.2 (tools/exports.ts save; pdf/panels.ts org-extract)

kind: fix · logged: v0.60.2 · 2026-11-10

PowerPoint, Word, picture and print exports call `ctx.flush()` first, so staged comments, form entries and new fields are in the output; Save as HTML, RTF and Excel and Organize's Extract selected used `d.id`, the version before them, so the outputs of one window disagreed. Both now flush first and use the flushed id; Extract maps the selected pages' source from the organizer's version to the flushed one, as `applyOrganize` does. Checked: `tsc --noEmit`; not run in a browser.

## 113. The palette on Home lists each dock command once · _v0.60.2 (app.ts Palette commands)

kind: fix · logged: v0.60.2 · 2026-11-10

On Home the palette lists Home's commands and then the workbench's. `homeCmds` spreads `dockCmds`, and the same four objects are added to the workbench's commands, so they were listed twice under one key; `patchList` keeps one node per key, and the other node was never updated, moved or removed, so a dead copy of each dock row stayed in the list (even under "Nothing matches") and in the workbench palette, which shares the instance. Workbench commands that are already Home commands are now left out of the Home list. Checked: `tsc --noEmit`; not run in a browser.

## 114. The Chat tab reloads its transcript after the event stream reconnects · _v0.60.2 (ui/chat-pane.ts ChatPane constructor, resync)

kind: fix · logged: v0.60.2 · 2026-11-10

`Events` turns a second `hello` on /api/events into `resync` for exactly this case, but nothing listened. When the engine restarted or the stream dropped while a reply streamed, `chat.done` was published while the window was not subscribed (the engine keeps no replay buffer), so the Chat tab kept "Claude is working..." and Stop, the reply stayed cut off, and the dock refused every new Chat question without a message until a reload. On `resync` a pane that has loaded once now clears, leaves the busy state and loads the stored transcript again, the same path `chat.adopted` takes; `load` turns busy back on if the engine says a reply is still running. Checked: `tsc --noEmit`; the engine restart during a reply was not run.

## 115. Batch's action list has its search field · _v0.60.2 (ui/batch.ts Batch constructor, load)

kind: fix · logged: v0.60.2 · 2026-11-10

Entry 14's guard (enhance the action select in `load` only if startup had not) always skipped: `startApp` runs `enhanceAllSelects(document)` synchronously after constructing Batch, long before `load`'s fetch of the action catalogue returns, so the select was always enhanced without the "Find an action" search. The constructor now enhances it with the search right after the markup is mounted, before `enhanceAllSelects` runs (which then skips it as already enhanced), and the guard in `load` is gone. The dropdown fills its list from the select's options each time it opens, so the options added later by `load` show. Checked: `tsc --noEmit`; not run in a browser.

## 116. The demo smoke clears each demo with the platform's Mod key · _v0.60.3 (tests/window/test_window.py test_every_demo_opens_from_start_as_a_new_pdf)

kind: fix · logged: v0.60.3 · 2026-11-11

The window test closed each demo with `Alt+Control+KeyH`, but the command's `Mod` is Cmd on macOS (`commands.ts` reads `metaKey` when `isMac`), so on a Mac the shortcut did nothing, the discard bar never showed and the click on `.fs-btn-danger` timed out after 15 s. Linux CI passed because `Mod` is Control there. The test now presses `Alt+ControlOrMeta+KeyH`, which Playwright maps to Meta on macOS and Control elsewhere. Checked on macOS arm64: before, 1 failed and 2 passed (the Locator.click timeout); after, 3 passed.

## 117. The window sends its window key · _v0.61.0 (io/window-key.ts; app.ts startApp; io/api.ts post, get; pdf/api.ts form, deleteIdentity, untrust; live/socket.ts connect, setAgents; ui/terminal-dock.ts connect; io/events.ts start, open)

kind: fix · logged: v0.61.0 · 2026-11-18

The engine now asks for a per-launch window key on the routes only the window uses (backend entry 119). `loadWindowKey` runs once at the top of `startApp`, before anything else talks to the engine: it takes `window.__FORMPDF_WINDOW_KEY`, which the desktop shell's initialization script sets only on the engine's own origin, and deletes the global; without it (run from source) it asks `POST /api/window/key` once and keeps the answer in `sessionStorage`, so reloading the same tab still works after the engine has given the key away. The key lives in a module variable. `api.get` and `api.post` send it on every call, as do the three raw fetches in `pdf/api.ts` (uploads through `form`, deleting an identity, untrusting a certificate). The live socket puts it in each `hello`, the terminal socket sends `{type: 'key'}` before the first resize, and `Events` opens `/api/events` with a one-time ticket and, when the stream closes for good (a spent ticket after a reconnect gives 403, which an EventSource does not retry), fetches a new ticket and opens again after 1.5 s; `lastSeq` stays on the instance, so the first hello after that still reads as a resync.

No node is created, changed or moved by any of this; it adds one awaited local request at boot when run from source. Checked: `npx tsc --noEmit` clean. Not run in a browser or the desktop window.

## 118. Every write the window makes carries the key · _v0.61.0 (pdf/api.ts act, actFile; ui/batch.ts upload; tools/assistant.ts question delete; tools/lists.ts list delete)

kind: fix · logged: v0.61.0 · 2026-11-18

The engine now refuses any write without the window key (backend entry 122). `api.post`, `form`, `deleteIdentity` and `untrust` already sent it; the remaining raw `fetch` calls with a write method were `pdfApi.act` and `actFile` (POST `/act/{name}`), the Batch upload (POST with FormData), the Assistant's question delete and the action list delete (DELETE). Each now adds `keyHeaders()` to its own headers. A search of `frontend/src` for `fetch(`, `XMLHttpRequest`, `sendBeacon` and `method:` finds no other write. No DOM change. Checked: `npx tsc --noEmit` clean; not run in a browser.

## 119. AMOLED Black, the profile · _v0.61.0 (ui/themes.ts THEMES, ThemeProfile, applyTheme)

kind: feat · logged: v0.61.0 · 2026-11-19

A true-black theme for OLED screens, id `amoled`, label "AMOLED Black", after High Contrast: window, panels, node and canvas `#000000`, `--bg-tertiary` `#141414` (inputs, menus and selected rows use it as their only fill), borders `#262626` and `#3a3a3a`, text `#ededed`, `#a6a6a6` and `#858585` (17.9, 8.6 and 5.7 to 1 on black); the accent is the app's own, unchanged. It also sets `--grid-color` to white at 10%, as High Contrast does, because the PDF pasteboard draws its dot grid from it and a theme that left it out would keep the previous theme's grey. `ThemeProfile` gains `oled?: boolean`; `applyTheme` sets `data-oled` on `html` for an oled profile and removes it for every other, touching the attribute only when it changes. The picker and the swatch grid are built from `THEMES`, so no control was added. No node is created or moved by a switch.

## 120. AMOLED Black in the pre-paint script · _v0.61.0 (index.html pre-paint script OLED, PROFILES)

kind: feat · logged: v0.61.0 · 2026-11-19

The pre-paint script holds a second copy of the profile table, so `amoled` is added there too (28 profiles in each table before, 29 after, rows in step), with an `OLED = { 'amoled': 1 }` table and `data-oled` set beside the variables before first paint. A theme in one table and not the other would paint Studio Dark first and switch later, which is a flash. The row is `[bg, panel, tertiary, border, border-light, text, text-2, muted, canvas, grid, node]` like the Studio row; `html` background is its first value, `#000000`.

## 121. AMOLED Black, the tokens and the large surfaces · _v0.61.0 (styles/tokens.css :root[data-oled]; pdf.css; dock.css; shell.css)

kind: feat · logged: v0.61.0 · 2026-11-19

`:root[data-oled]` takes the hover tint and the soft border from white at 6% and 8% to 10% and 12%, which over black gave too little contrast, and `--surface-raised` (the hover and selected fill of buttons, tabs, segments) from 8% to 12% of the text colour, because at 8% it came out `#131313`, 1.1 to 1 on black. CSS hangs on the flag, never on the theme id, so another OLED profile needs only the flag. Surfaces that mix a little of the palette into their fill and so were `#0a0a0a`: the workbench title bar, the tool ribbon and the pages side panel (`--surface-1`, pdf.css), the dock head and ask line (dock.css), the image preview of a home card (shell.css) take `--bg-primary`; the home nav hover took `--surface-1`, now `--bg-hover`. A PDF page and its thumbnails keep the document's colour. No other theme changes.

## 122. A reload tries the kept window key before it asks for a new one · _v0.61.0 (io/window-key.ts loadWindowKey)

kind: fix · logged: v0.61.0 · 2026-11-19

Run from source, the page asked `POST /api/window/key` first on every load and only then fell back to the key kept in `sessionStorage`. The engine gives the key once, so each reload was answered 409 and the engine counted it as a second claim that never happened. `loadWindowKey` now reads the kept key first and asks `POST /api/window/ticket` with it; a ticket back means the key still works and the bootstrap route is not called. Only when there is no kept key or the engine no longer accepts it (it was restarted) does it ask the bootstrap route, and if that answers nothing it keeps the old fallback. The packaged global still comes first. No DOM change. Checked in headless Chrome against the engine from source: load and two reloads gave one bootstrap request (200, no 409), and the page's own write (opening a PDF) gave 200 after each; with the engine restarted under the same tab, the kept key was refused (403), the bootstrap answered 200 and the write gave 200. Before the change the same run gave 200, 409, 409.

## 123. The shell waits at most 10 seconds for the engine's address and key line · _v0.61.0 (src-tauri/src/main.rs setup read loop; Cargo.toml, Cargo.lock)

kind: fix · logged: v0.61.0 · 2026-11-19

The loop that reads the engine's first lines waited without limit for the address and the key line. It now reads with `tokio::time::timeout_at` against one deadline of 10 seconds taken before the first read, so the limit is for both lines together and a line that arrives late does not restart it. When the deadline passes, or the channel closes, the loop ends. The step after it now opens the window only when it has the address and the key; otherwise it takes the existing path (close the splash, show "The formpdf engine failed to start", stop the engine, exit), so a window that cannot write is never opened. `tokio` is declared in `Cargo.toml` with the `time` feature and added to the `formpdf` entry of `Cargo.lock`; it is already in the lock at 1.53.2 and `tauri-plugin-shell` 2.4.1 already requires its `time` feature. Read against tauri 2.12.2 (`async_runtime::Receiver` is `tokio::sync::mpsc::Receiver`, so `recv` can be cancelled by the timeout and the global runtime is `Runtime::new()`, which has the time driver) and tokio 1.53.2 (`timeout_at(Instant, impl IntoFuture)`). Not compiled: the system WebKit libraries are missing here, so this was read, not built.

## 124. The engine gets as long to start as before; the 10 seconds cover only the key · _v0.61.0 (src-tauri/src/main.rs setup read loop; Cargo.toml, Cargo.lock)

kind: fix · logged: v0.61.0 · 2026-11-19

Entry 123 put one 10 second deadline, counted from the moment the engine process is spawned, on the whole start. On `origin/main` the loop had no limit, and a first launch of a packaged engine (cold disk, a virus scan, unpacking) can take longer than 10 seconds, so a healthy app would have shown "engine failed to start". The first loop is now exactly what it was on `origin/main` (read until the address line arrives, no limit; an engine that terminates ends it) and still remembers the key line if it passes by. Only after the address has arrived does a second loop give the key at most 10 seconds, with `try_recv` and a 20 millisecond sleep through `tauri::async_runtime::spawn_blocking`, the same wait FormPath and FormTxt use; it ends at once if the engine terminates. With no key by then the existing failure path runs and no window opens, as before. Because no `tokio` call remains, the `time` feature and the `tokio` line in `Cargo.toml` and the `formpdf` entry of `Cargo.lock` that entry 123 added are taken out again, and both files are byte-identical to `origin/main`. `rx` is `tokio::sync::mpsc::Receiver<CommandEvent>` (tauri 2.12.2 `async_runtime`, tauri-plugin-shell 2.4.1 `spawn`), so `try_recv` exists. Seen running: the engine from source with the packaged-mode variable prints the key line first (line 1) and the address line later (line 5), flushed. The loop was copied into a scratch crate (tokio and regex only, outside the repo) and run against fake event streams: key then address at once opens at 0 seconds; no event for 25 seconds and then key and address opens at 25 seconds; address then key 4 seconds later opens at 4 seconds; address then nothing, whether the stream stays open or ends, fails at 10 seconds; the engine ending before an address, or right after it, fails at once. Not compiled in the real shell (the system WebKit libraries are missing here); `rustfmt --check` parses the file and reports only formatting differences that were there before.

## 124. Preferences says once when the saved agent permission was reset · _v0.61.0 (ui/app-dialogs.ts PreferencesDialog body, show; styles/app-dialogs.css; ui/i18n/*.ts)

kind: feat · logged: v0.61.0 · 2026-11-19

When the engine finds that the stored agent permission was changed outside the app it answers `sealBroken: true` from `GET /api/settings` and treats the choice as Ask (backend entries 120 and 121). Nothing in the window said so. The Outside Agents group of Preferences now ends with one note, `.fs-dlg-seal-say`, filled by the settings read that `show` already makes: "The saved agent permission was changed outside formpdf, so it is back to Ask." It is empty otherwise, and it is gone the next time Preferences opens after the person has picked a choice, because that write seals it again. The note is the last node of its group and has a reserved line (`min-height: 1.45em`, the note's own line height), so filling it moves nothing; measured with and without the text, every box in the dialog had the same top and height. It is a new node only in the sense that it is built with the dialog; no node is replaced. The string is in the 23 language files that carry the full table (es-MX and fr-CA fall back to es and fr). Checked in headless Chrome against the engine from source with a stand-in keyring: a write from the page sealed the file, a hand edit to Allowed was reported as broken and Ask, and the note showed in English and, with `fs-language` set to de, in German. The Consent dialog was not changed.

## 125. Open terminals follow a live theme switch · _v0.61.0 (ui/terminal-dock.ts TerminalDock constructor)

kind: fix · logged: v0.61.0 · 2026-11-19

The dock gave each terminal its colours once, when the terminal was mounted, from `--surface-0` and `--text-primary`. Switching theme afterwards left every open terminal in the old colours: with Studio chosen first and AMOLED Black after, the terminal body stayed `#111111` with `#f7f7f7` text in a dock that was otherwise `#000000` (measured in headless Chrome, 1440 by 900, CPU 4x slower, slow network, cache off). The dock now listens to `nm:ui-settings-changed`, which every theme and accent change already sends, and sets `term.options.theme` on each open terminal from the same `theme()` that mounting uses. No node is created or moved: xterm repaints its own canvas. Measured after the change, same setup: the xterm screen is `#000000` at four corners and the centre, text `#ededed`; the dock, its head, the Ask line, the Chat tab (bar and log) and the tool ribbon are `#000000` too. The live switch Studio, AMOLED Black, Studio with the dock open (a terminal tab, the Chat tab) and Preferences open: 5332 elements before and after each switch, none new, none removed, no box moved except the rotating spinner icon, whose box changes with its animation. The ANSI colours are xterm's own and were left alone: on `#000000` black is 1.7 to 1, bright black 2.9, blue 3.5, red 3.6, magenta 3.2 and the rest above 5, which is better than on Studio's `#111111` (1.5, 2.6, 3.2, 3.2, 2.9), so AMOLED does not make any terminal colour harder to read than the default theme does.

## 126. The dock is the family's shared module 2.0.1 · _v0.61.0 (src/dock/ whole; src/dock-adapter.ts; styles/dock-tokens.css; styles/dock.css; app.ts; index.html; live/socket.ts; live/agent.ts; ui/chat-pane.ts; ui/i18n.ts SKIP; ui/terminal-dock.ts removed)

kind: feat · logged: v0.61.0 · 2026-11-19

`src/dock/` is formvis's `frontend/src/dock` at commit 1ee307fc, 15 files, copied byte for byte. Nothing in it is edited here; `./formpdf agents sync --check` fails and names the file when one does not match `MANIFEST.json` or imports from formpdf. Everything formpdf-specific is in `src/dock-adapter.ts` and `styles/dock-tokens.css`.

Decisions, and why:

- Storage key `formpdf.dock` (no other store used that name). The old keys were a bare number (`fs-dock-h`) and a bare word (`fs-dock-last`), so `dockLegacy.read` converts them; the module moves them once and deletes them. The pre-paint block in index.html reads only the new key: with only old keys present the dock was never open at launch, so there is nothing to reserve.
- Chat stays formpdf's own (`chat: { pane(host) }`): Markdown replies, page buttons and pictures on tool chips, the usage meter, From Claude Code and the kept history are not in the module's Chat. The module hides its ask line for the whole dock when the app owns the Chat pane (dock.css:65), so `ChatPane` now has its own line (`.fs-chat-ask`) and `claudeLine(dock)` appends formpdf's own "Ask Claude Code" line to `dock.root` and hides it while the Chat tab is active (`dock.onTab`, `dock.activeTab()`). Both are the app's elements with the app's classes; the stage is the same height on every tab, as before.
- The chord is the one formpdf had: Cmd+J on macOS, Ctrl+J elsewhere, never under an open dialog (`isDockChord`). Shift and Alt with the chord (Claude Code, Chat) are still taken by app.ts's capture listener, and `passKey` names exactly those two so a terminal leaves them alone. Plain Mod+J is now the module's listener; app.ts no longer handles it.
- The question an outside agent causes no longer goes through `AgentBridge.run`: `LiveClient` hands the `consent` tool call and `consentWithdrawn` to the adapter (`onConsent`, `onWithdrawn`) and the answer goes back with `LiveClient.result(id, ...)`. Waiting questions are kept in `sessionStorage` (`formpdf.consentWaiting`) because the engine asks once and does not ask a reloaded window again; a kept question is shown again until its `expires`, and its answer still reaches the engine because the engine waits on the id. Escape is Deny, as closing the old dialog was. The old dialog's three sentences are the request's `notes`.
- `t` returns the English: the page translator walks the DOM. `[translate="no"]` joined its skip list so terminals and whatever the module marks are left alone. The module's new sentences are not in the 25 tables yet and show in English.
- `body:not(.app-ready) .ft-dock { visibility: hidden }`: a dock remembered open would otherwise paint before the app is revealed.
- Head icons are the module's (owner decision E of the dock spec); the title bar keeps its own Claude Code mark.

Removed, quoted. `ui/terminal-dock.ts` (398 lines, whole text: `git show 3093098:frontend/src/ui/terminal-dock.ts`); its parts that carried behaviour:

```ts
const HEIGHT_KEY = 'fs-dock-h';
const LAST_KEY = 'fs-dock-last';
const MIN_H = 160;
export function isDockCombo(e: KeyboardEvent): boolean {
  return (isMac ? e.metaKey : e.ctrlKey) && e.code === 'KeyJ';
}
    this.root.addEventListener('keydown', (e) => { if (!isDockCombo(e)) e.stopPropagation(); });
  private applyHeight(): void {
    const max = Math.max(MIN_H, Math.round(window.innerHeight * 0.75));
    const h = Math.min(max, Math.max(MIN_H, this.height));
    document.documentElement.style.setProperty('--fs-dock-h', `${h}px`);
  }
  private async openFresh(): Promise<void> {
    const last = lastKind();
    if (last === 'chat') { await this.showChat(); return; }
    const installed = last === 'shell' ? false : await api.get<{ installed?: boolean }>('/api/claude/status').then((s) => !!s.installed, () => false);
    if (installed) await this.claude();
    else await this.terminal();
  }
  private async send(): Promise<void> {
    const text = this.ask.value.trim();
    if (!text) return;
    const extra = this.context();
    if (this.active === 'chat' && this.chatPane?.isBusy()) return;
    this.ask.value = '';
    if (this.active === 'chat' && this.chatPane) await this.chatPane.send(text, extra, this.note());
    else await this.claude(extra ? `${text} (${extra})` : text);
  }
    socket.addEventListener('open', () => { socket.send(JSON.stringify({ type: 'key', key: windowKey() })); this.sendSize(t); });
    socket.addEventListener('message', (msg) => {
      const data = String(msg.data);
      if (data === '{"type": "exit"}') {
        t.term.write(`\r\n\x1b[2m[${t.kind === 'claude' ? 'Claude Code' : 'shell'} exited · Restart runs it again]\x1b[0m\r\n`);
        return;
      }
      t.term.write(data);
    });
```

From `styles/dock.css`, lines 1 to 28 (the `.fs-dock*` and `.fs-term` rules); the ones that placed the dock:

```css
html.is-dock-open .fs-pdfwb, html.is-dock-open .fs-home { bottom: var(--fs-dock-h); }
html.is-dock-open body:not(.nm-home) #overlay-root { z-index: var(--z-modal); }
.fs-dock { position: fixed; left: 0; right: 0; bottom: 0; height: var(--fs-dock-h, 300px); z-index: var(--z-dock); display: grid; grid-template-rows: 34px minmax(0, 1fr) 40px; min-width: 0; min-height: 0; background: var(--surface-0); color: var(--text-primary); border-top: 1px solid var(--line-1); font-family: var(--font-ui); }
.fs-dock-rsz { position: absolute; top: -3px; left: 0; right: 0; height: 6px; cursor: row-resize; z-index: var(--z-raised); touch-action: none; }
.fs-term { position: absolute; inset: 6px 4px 0 10px; }
:root[data-oled] .fs-dock-head, :root[data-oled] .fs-dock-ask { background: var(--bg-primary); }
```

From `live/agent.ts`, the dialog and its branch in `run`:

```ts
class Consent extends Dialog {
  constructor() {
    super('Allow agents to edit?', 460);
    this.button('Not now', 'ghost', () => this.finish(false));
    this.allowBtn = this.button('Allow', 'primary', () => this.finish(true));
    this.onClose = () => this.finish(false);
  }
  ask(agent: string): Promise<boolean> {
    this.setTitle(`Allow ${agent} to edit your PDFs?`);
    setText(this.lead, `${agent} is connected to formpdf and asks to change PDFs and write files for you.`);
    this.open(this.allowBtn);
    return new Promise((r) => { this.resolve = r; });
  }
}
    if (name === 'consent') {
      const agent = str(args.agent) || 'An agent';
      this.consentAsk ??= this.ask(agent).finally(() => { this.consentAsk = null; });
      const allowed = await this.consentAsk;
      return { content: [{ type: 'text', text: allowed ? 'The person allowed agents to edit PDFs.' : 'The person did not allow agents to edit PDFs for now.' }], structuredContent: { allowed } };
    }
```

Not kept, because the module does not serve it: the first ever open preferring Claude Code when it is installed (the module opens a shell, or Chat when Chat was last); the chord in the Claude Code button's tooltip (the Chat tooltip carries its chord through `strings.chatAbout`); the two button weights in the module's own bars. Measured in headless Chrome at 1440 by 900 against the engine from source: dock closed 0 pixels differ from before; open on a shell 795 (head icons and the four new head buttons); open on Chat about 2,000 (the same head band).

## 127. One ask line under every dock tab, the module's · _v0.61.0 (src/dock/ whole, module 2.1.0; src/dock-adapter.ts claudeLine removed, strings, chat; app.ts; ui/chat-pane.ts constructor, send, ask, shown, hidden, closed, scroll; styles/dock.css)

kind: feat · logged: v0.61.0 · 2026-11-19

`src/dock/` is formvis's folder at commit 8bbdf61b (module 2.1.0), copied byte for byte. With it the adapter says `chat: { pane, ask: 'line' }`: the module's own line shows under every tab. On Chat the text goes to the pane's `send`; under a terminal it opens Claude Code with the text, and `terminal.open` adds where the person is, as before. `strings.askPlaceholder` and `strings.chatPlaceholder` keep formpdf's two sentences. The pane now answers `send` with whether the text was taken (false while Claude works, false when the engine refused), gives `busy()`, reads the conversation in `shown()` in place of at construction, stops pinning the log to its end while `hidden()`, and on `closed()` forgets what it drew so the next show reads the engine's state again. The guide's "how to ask" step points at the line, so formpdf's own `tourChatBody` is gone and the module's sentence shows.

Removed from `src/dock-adapter.ts`, the app's own line that was appended to `dock.root` and hidden on Chat (and its call `claudeLine(dock);` in `app.ts`):

```ts
export function claudeLine(dock: Dock): void {
  const form = el(`<form class="fs-chat-ask fs-dock-ask" autocomplete="off">
<span class="fs-chat-ask-mark">${icon('agent', 15)}</span>
<input class="fs-input fs-chat-ask-input" type="text" spellcheck="false" placeholder="Ask Claude Code to work on the open PDF" aria-label="Ask Claude Code">
<button type="submit" class="fs-icon-btn is-sm" title="Send" aria-label="Send">${icon('send', 14)}</button>
</form>`);
  const input = q<HTMLInputElement>(form, '.fs-chat-ask-input');
  form.addEventListener('submit', (e) => {
    e.preventDefault();
    const text = input.value.trim();
    if (!text) return;
    input.value = '';
    void dock.claude(text).then((sent) => { if (!sent && !input.value) input.value = text; });
  });
  const sync = (): void => setHidden(form, dock.activeTab() === 'chat');
  dock.onTab = sync;
  dock.root.appendChild(form);
  sync();
}
```

and from the adapter's `strings` and `chat.pane`:

```ts
      tourChatBody: 'Open Chat with the speech bubble, type what you want in its line, for example "{example}", and press Enter. Claude does it in {app}, and each turn can be undone.',
        void chat.load();
        return { send: (text) => { void chat.ask(text); }, focus: () => chat.focus() };
```

Removed from `ui/chat-pane.ts`, the pane's own line, its field, its listener and `focus`:

```ts
<form class="fs-chat-ask" autocomplete="off">
<span class="fs-chat-ask-mark">${icon('agent', 15)}</span>
<input class="fs-input fs-chat-ask-input" type="text" spellcheck="false" placeholder="Ask Claude about the open PDF (Enter to send)" aria-label="Ask Claude">
<button type="submit" class="fs-icon-btn is-sm" title="Send" aria-label="Send">${icon('send', 14)}</button>
</form>
  private readonly input: HTMLInputElement;
    this.input = q<HTMLInputElement>(this.root, '.fs-chat-ask-input');
    q(this.root, '.fs-chat-ask').addEventListener('submit', (e) => { e.preventDefault(); const text = this.input.value; this.input.value = ''; void this.ask(text).then((sent) => { if (!sent && !this.input.value) this.input.value = text; }); });
  focus(): void { this.input.focus({ preventScroll: true }); }
```

`send` there returned nothing and `ask` answered true whenever it had tried:

```ts
  async send(text: string, context = '', note = ''): Promise<void> {
    try { await api.post('/api/chat/send', { text, context, note }); } catch (err) { this.onFail(err); }
  }
    await this.send(said, this.context(), this.note());
    return true;
```

Removed from `styles/dock.css`, the rules for both lines, and the pane's third grid row (`grid-template-rows: 30px minmax(0, 1fr) 40px` is now `30px minmax(0, 1fr)`):

```css
.fs-chat-ask { display: flex; align-items: center; gap: var(--space-2); padding: 0 var(--space-2); background: var(--surface-1); border-top: 1px solid var(--line-0); }
.fs-dock-ask { flex: none; height: 40px; }
.fs-dock-ask[hidden] { display: none; }
:root[data-oled] .fs-chat-ask { background: var(--bg-primary); }
.fs-chat-ask-mark { display: inline-grid; place-items: center; color: var(--accent-color); }
.fs-chat-ask-input { flex: 1; height: 28px; }
.fs-chat-ask .fs-icon-btn { width: 28px; height: 28px; }
```

## 128. A dock layout moved from the old keys counts as seen, and the terminal keeps formpdf's inset · _v0.61.0 (src/dock-adapter.ts dockLegacy; styles/dock-tokens.css)

kind: fix · logged: v0.61.0 · 2026-11-19

`dockLegacy.read` now answers `seen: true` with what it read from `fs-dock-h` and `fs-dock-last`, so module 2.1.0 writes it with the moved layout and a person who already used formpdf's dock is not walked through the guide on the next open. A person with no stored layout still gets it. Replaced:

```ts
    const out: Partial<DockState> = {};
```

`--dock-stage-pad: 6px 4px 0 10px` in `styles/dock-tokens.css` gives the terminal the inset formpdf's own dock had (`.fs-term { position: absolute; inset: 6px 4px 0 10px; }`, entry 126); under module 2.0.1 the padding was the module's literal `4px 8px 0`. The Chat pane fills the stage as before; only a terminal moves, by 2 pixels.

## 129. The dock folder is module 2.2.0, and Antigravity is the fourth agent tab · _v0.62.0 (src/dock/ whole, agents.ts new; src/dock-adapter.ts record, formpdfDock, tabs, terminal.open, agentStatus)

kind: feat · logged: v0.62.0 · 2026-11-19

`src/dock/` is formvis ddc893ae byte for byte: 16 entries with `MANIFEST.json`, `agents.ts` new, nine of the others changed. In 2.2.0 the agent kinds are data the adapter gives, so a fourth program needs no change inside the folder.

The adapter is now `DockAdapter<'antigravity'>`: `tabs().builtin` lists `antigravity`, `terminal.open('antigravity', ...)` goes to `POST /api/agents/open` like Codex and Cursor, a terminal record of that kind keeps its kind, and `agentStatus()` returns the `antigravity` key. For any of the four programs that the engine did not find running, the engine's own sentence (where it looked, the install line) is passed as `note`.

Checked: `tsc --noEmit` is clean and the shared folder matches its manifest. Not looked at in a browser, in the desktop window, or on macOS or Windows; the new button and row were not seen on screen here. The engine side was run with a stand-in `agy` (backend entry 129).

## 130. The shell tells its engine which process it is · _v0.63.0, logged 2026-11-19 (src-tauri/src/main.rs setup, the engine start)

kind: fix · logged: v0.63.0 · 2026-11-19

The engine now watches the process named in `FORMPDF_SHELL_PID` and leaves when it ends, and a frozen engine that is given no such process takes itself for one started alone: it opens the app and serves nothing (backend entry 131). So the shell sets `FORMPDF_SHELL_PID` to its own process id where it starts the engine. One line; without it the app as built would not get an engine.

This is the only part of the family's shell-side pattern that is in. Not built, and held for the next pass: the job object that ends the engine with the shell on Windows (`win_job.rs`), the failure text with the engine's last lines and the log's path (`engine_start.rs`), a limit on the wait for the address, and showing the failure dialog before the loading window is closed. The shell starts its engine through tauri-plugin-shell and still does.

Not compiled: the desktop shell cannot be built on the machine this was written on. The line was read against the two `.env` calls above it (`std::process::id()` is a `u32`, `.to_string()` gives the `String` the call takes). Not run on Windows or macOS.

## 131. A failed start says its sentence before the loading window closes · _v0.63.0, logged 2026-11-19 (src-tauri/src/main.rs setup, the branch taken when the engine gave no address and key)

kind: fix · logged: v0.63.0 · 2026-11-19

When the engine gave no address and key, the shell closed the loading window and then showed its message. At that moment the loading window is the only one, and on Windows an app can end when its last window closes, so the person could see nothing at all. The message is now shown first, and the loading window is closed only after it returns; then the engine is stopped and the app ends as before.

The sentence is new too. Since entry 131 of the backend log only one engine can use a data folder, so the most likely reason for an engine that gives no address is another copy that is already open (the desktop app allows one copy, but an engine started from a checkout holds the folder as well). The sentence says to use that window, or to open FormPDF again, and where the engine's log is: `Logs/formpdf-engine.log` in the data folder, which is `Formpdf` in the home folder unless `FORMPDF_DATA_DIR` names another (`backend/app/core/config.py` data_dir).

Still held from entry 130: the job object, the engine's last lines and exit code in the message, and a limit on the wait for the address.

Not compiled: the desktop shell cannot be built on the machine this was written on. One string, and one existing statement (`close_splash(&handle);`) moved below the `blocking_show()` call it stood above; no name or type is new. Not run on any system.

## 132. The engine ends with the app on Windows, a failed start says why, and the wait for the address has a limit · _v0.64.0, logged 2026-11-20 (src-tauri/src/win_job.rs; src-tauri/src/engine_start.rs; src-tauri/src/main.rs kill_backend, start_limit, engine_failed, setup; Cargo.toml, Cargo.lock)

kind: fix · logged: v0.64.0 · 2026-11-20

The rest of the shell side held in entries 130 and 131, after FormVis, whose shell also starts its engine through tauri-plugin-shell; the start stays there.

- `win_job.rs` (Windows only): one job object with "kill on job close". The engine is put in it by its process id right after the start (`hold_pid(child.pid())`), so when the app ends in any way, a crash or Task Manager included, Windows ends the engine. `kill_backend` ends the job first and then the child.
- `engine_start.rs`: the sentence for each way a start can fail (the engine program missing, not started, stopped with exit code 2 because another engine holds the data folder, 5 because the data folder cannot be used, any other code, no code, a wait that ran out, the window that could not open), then the engine's last 12 lines (each cut at 300 characters, never the window key line), then the log's full path. The path follows `backend/app/core/config.py`: `FORMPDF_DATA_DIR` with a leading `~` taken as the home folder, else `Formpdf` in the home folder, then `Logs/formpdf-engine.log`.
- The read loop takes the engine's lines and two timers from one channel. The address has 90 seconds (the owner's number for every app); before this an engine that never gave its address left the loading window up for good. After the address the key line has 10 seconds, as before. When the engine stops, one more second is given for its last lines, and the message carries its exit code.
- Every failure, a start that never happened included, shows the dialog first, then closes the loading window, ends the engine and leaves.

`windows-sys` 0.61.2 was already in `Cargo.lock` (through other crates); it is now also a direct dependency on Windows, with the features for job objects and processes. A copy of `src-tauri` with `cargo update --workspace --offline` locked 0 packages and left `Cargo.lock` unchanged.

Checked here: a scratch crate holding these two files passes `cargo check --target x86_64-pc-windows-msvc`, and `cargo test` runs the 4 tests of `engine_start.rs` (all pass). Not compiled as part of the shell, which cannot be built here: `main.rs` was read line by line against FormVis `src-tauri/src/main.rs` for every name, type and `cfg`. Not run on Windows or macOS.

## 133. The shared panel module is 2.2.1: its guide names Codex, Cursor and Antigravity · _v0.64.0, logged 2026-11-20 (dock/ from FormVis 23b01889; backend/tests/test_agent_manifest.py)

kind: change · logged: v0.64.0 · 2026-11-20

Every file of `frontend/src/dock/` was copied unchanged from FormVis commit `23b01889`, `MANIFEST.json` included. Three files differ from 2.2.0: `strings.ts` (the guide's two sentences for a computer that has Claude Code, `tourInstalledBody` and `tourReadyBody`, each end with "Codex, Cursor and Antigravity each get a button of their own here when they are on this computer."), `CONTRACT.md` and `MANIFEST.json`. The adapter needs no change. FormPDF carries no translations of the panel's sentences, so no table changed. The manifest test now expects 2.2.1.

Ran: `setup/agents.py sync --check` in step; `tests/test_agent_manifest.py` and `tests/test_dock_contract.py` 25 passed.

## 134. Every sentence that lists the agent programs names all four · _v0.65.0, logged 2026-11-20 (ui/home.ts side bar; ui/app-dialogs.ts AI provider, install note, welcome; tools/assistant.ts; tools/access.ts; automation/command-meta.ts; ui/i18n/*.ts; backend app/services/ai.py LABEL)

kind: change · logged: v0.65.0 · 2026-11-20

The side bar button, the AI provider choice "Your agent (...)", the note of the Agents dialog's "All at once" tab, the welcome's "Bring in your agent" line and the two "answer my formpdf question" sentences named Claude Code, Codex and Cursor. They now name Claude Code, Codex, Cursor and Antigravity, in that order. `./formpdf agents install` already sets up Antigravity for the user, so the install note is true as written. The English sentence is the lookup key, so the six keys and their values changed together in each of the 23 full tables (es-MX and fr-CA hold none of them). The translations add Antigravity with each language's own list word and case ending (Finnish -lle and -ssä, Hungarian -nek, -ben and -t, Turkish 'ye, 'de and 'yi); no native speaker has read them. The backend's provider label in `ai.py` says the same as the window. The agents' command catalogue (`command-meta.ts`, two rows) says the same; its generated copy in the harness skill's `references/commands.md` was changed in the same two rows by hand, because the generator reads a catalogue the window writes when it runs, and both skill folders were brought in step with `setup/agents.py sync`.

The table key "Let Claude Code, Codex and Cursor read and edit PDFs" is not in the source any more (it is one of the keys `setup/i18n.py parity` counts as no longer in the source), so nothing on screen shows it; it was left as it was.

Ran: `setup/i18n.py parity` gives the same lines before and after (no table got worse); `setup/agents.py sync --check` in step.

## 135. Preferences has a place for Codex, Cursor and Antigravity beside Claude Code's · _v0.65.0, logged 2026-11-20 (ui/app-dialogs.ts Preferences markup, the field loop, the settings fill; ui/i18n/*.ts)

kind: change · logged: v0.65.0 · 2026-11-20

Under "Claude Code program" the Agents part of Preferences now has "Codex program", "Cursor program" and "Antigravity program", each with the same "Leave empty to find it automatically" placeholder. They are filled from `/api/settings` and saved on change through the same loop as the Claude Code field, so they go to the sealed choice the backend keeps (backend HASHOUT 134). The three labels are in each of the 23 full tables, right after "Claude Code program", built the way each table builds that label; no native speaker has read them.

Ran: `setup/i18n.py parity`: 2503 keys (three more), every full table three entries more, missing and stale counts unchanged.

## 136. Every FormVis token name resolves, and the one differing shared value takes FormVis's · _v0.66.0, logged 2026-11-20 (styles/tokens.css)

kind: change · logged: v0.66.0 · 2026-11-20

The family's design alignment, values pass: FormVis's token names are the family's names. `tokens.css` defined 133 of FormVis's 154; it now defines all 154. The one shared name whose value differed, `--text-muted` (#8a8a8b), takes FormVis's #717072. Every theme profile in `themes.ts` and in the boot table of `index.html` sets `--text-muted` on the root before first paint (Studio Dark's is already #717072), so this changes only the value under no profile.

Added with FormVis's values, because FormPDF had no such token: `--z-under` -1, `--z-local-2` 2, `--z-local-4` 4, `--z-local-5` 5, `--cv-rail-w`, `--cv-layers-w`, `--cv-row-h`, `--cv-thumb`, `--cv-checker-a`, `--cv-checker-b`, `--cv-ants-a`, `--cv-ants-b`, `--cv-pixel-grid`, `--cv-handle-fill`, `--cv-doc-edge`, `--cv-action-blue`, `--cv-action-violet`. Nothing in FormPDF uses them yet. Added with FormPDF's own values, because FormPDF has the corresponding token and its layout must not move: `--cv-titlebar-h` 44px (FormVis 40), `--cv-tabs-h` 32px (FormVis 34), `--cv-status-h` 28px (same), `--cv-options-h` 44px (FormVis 40: FormPDF's options row under its tabs). FormPDF's names are now aliases of them: `--fs-titlebar-h: var(--cv-titlebar-h)`, `--fs-tabs-h: var(--cv-tabs-h)`, `--fs-status-h: var(--cv-status-h)`, and `--fs-options-h` stays the tabs and the options row together, `calc(var(--fs-tabs-h) + var(--cv-options-h))`. The rules that set FormPDF's names elsewhere (`--fs-titlebar-h: 38px` under the macOS overlay title bar in `shell.css`, `--fs-options-h: 0px` in the viewer in `pdf.css`) are untouched and still win where they did. FormPDF's own names with no FormVis counterpart stay as they were: `--z-page-layer`, `--z-page-pop`, `--z-float`, `--z-dock`, `--fs-pasteboard`, `--shadow-ink`, `--redact-ink`. Accent, base font size and every z-index value unchanged.

Seen: the built window of the tree before and after, each with its own engine, in Studio Dark, Light and AMOLED Black at 1440x900: Start, the Pages and search demo in the viewer (the page and the page list), the File menu open, and Preferences. The computed value of all 165 names on the root and on the workbench, before and after: the only differences are the 21 new names (empty before). `--text-muted` reads #717072 in Studio Dark, #8b887a in Light and #858585 in AMOLED Black, before and after. Pixel differences: 0 in 10 of the 12 pairs; Studio Dark File menu 187 pixels (a small red count badge drawn over the Print tab in one run only) and AMOLED Black Preferences 3071 pixels (the blurred glow behind the dialog's backdrop at the top): both are timing in the window behind, no colour of a token. No console error in either run.

## 137. A one-time note when agent access went back to Ask for the newly sealed Claude Code settings · _v0.66.0, logged 2026-11-29 (app.ts start; ui/toast.ts hold; ui/i18n/*.ts)

kind: change · logged: v0.66.0 · 2026-11-29

Backend entry 137 seals the Claude Code folder and first message and, once, puts agent access back to Ask for a person who had set them with agents allowed, storing `sealNote: "words"`. At start, when the settings carry that note, the window shows it as a toast held for 20 seconds (`toast` takes an optional hold; every other caller keeps its 3.6 or 6 second default) and clears it with `POST /api/settings {sealNote: ""}`, so it shows once. The toast root already exists, so nothing moves. The sentence starts with a capital so `setup/i18n.py keys` finds it, and every language table has it; parity is unchanged (104 missing per full table before and after).

Seen: the built window against an engine with a stand-in keyring and a settings file of the earlier shape showed the note, the engine then held no note, and a reload showed none. `npm run build` passes; window smoke 3 passed.

## 138. Preferences > About shows the third-party notices · after _v0.66.0, unreleased, logged 2026-11-29 (ui/app-dialogs.ts RAIL_ICONS, noticesGroup; ui/icons.ts pfAbout; styles/app-dialogs.css .fs-prefs-notices; ui/i18n/*.ts)

kind: feat · logged: unreleased · 2026-11-29

Preferences has an About section with one group, Third-Party Notices: a line saying what it is and a closed "Show the notices" disclosure. Opening it the first time fetches GET /api/notices with the window key and puts the text in a scrolling monospace block (`data-no-i18n`, so the page translator never walks the licence texts). A failed fetch says so and names THIRD-PARTY-NOTICES.txt beside the app, and the next opening tries again. Nothing is fetched until the disclosure is opened, and the block is filled in place, never rebuilt. The five new English strings are in every language table; `setup/i18n.py parity` is unchanged at 104 missing per language.

## 139. Menu bar menus and their submenus stay under the bar and take a 75% cap · _v0.67.0, logged 2026-11-30 (ui/menu.ts MENU_SHARE, MENU_PAD, menuCap, PopupMenu.floor, openUnder, openBeside; MenuBar.open)

kind: fix · logged: v0.67.0 · 2026-11-30

FORM-MENU-OVERLAP-FIX 1.2.0, section 3. `MenuBar.open` placed its menus with `openAt`, the routine meant for menus opened at a point: when a menu did not fit below its button it was flipped above and clamped to 4 pixels from the window top, so a long File, View or Window menu in a short window covered the menu bar. The stylesheet's `max-height: calc(100vh - 8px)` was larger than the room under the bar, so it did not help. Submenus clamped their top to the window top the same way.

Bar menus now open with `openUnder(x, y)`: the top is the button's bottom plus 4 and nothing moves it up, the left is kept inside the window, and an inline `max-height` of `menuCap(y)` (the smaller of 75% of the window and the room down to 4 pixels above its bottom) is set while the panel is still `visibility: hidden`, before it is measured, so it never paints at the wrong size. What does not fit scrolls. The menu keeps its top as `floor`. `openBeside` reads the floor of its root menu, takes the same cap before measuring, and never sets a submenu's top above that floor; it still opens beside its row. The bar already closes its menu on window resize, so the cap follows the window height.

Removed from `openBeside` and `MenuBar.open`:

```ts
    this.panel.scrollTop = 0;
    const w = this.panel.offsetWidth, h = this.panel.offsetHeight, pad = 4;
    const y = Math.max(pad, Math.min(row.top - pad, window.innerHeight - h - pad));
    m.menu.openAt(b.left, b.bottom + 4);
```

## 140. A cut-off menu shows a fade and a small pill while rows remain below · _v0.67.0, logged 2026-11-30 (ui/menu.ts PopupMenu.list, constructor, setItems, showSub, openAt, openUnder, openBeside, showMore; styles/dialogs.css .fs-menu, .fs-menu-list, .fs-menu-more)

kind: feat · logged: v0.67.0 · 2026-11-30

FORM-MENU-OVERLAP-FIX 1.2.0, section 3a and rule 8. The menu card is see-through glass, so a gradient painted over the rows would show as a band, and a mask on the card would fade its glass, border and shadow too. The card (`.fs-menu`) therefore no longer scrolls: it is a flex column holding `.fs-menu-list`, which scrolls and carries the mask, and `.fs-menu-more`, the pill (56 by 12, 6 pixels above the bottom, glass border and background, a 1.5 stroke `currentColor` chevron, `pointer-events: none`). Every place that wrote rows to the panel or read its `scrollTop` now uses the list; the inline `max-height` stays on the card. Nothing outside `menu.ts` reads the panel's children or `scrollTop` (the workbench only adds a class to it).

`showMore` sets `has-more` on the card while the list has more than a pixel left below. It runs on the list's `scroll`, after `setItems` when rows change on an open menu, and at the end of `openUnder` and `openBeside` with `instant`, which sets `no-fade`, flushes style and removes it, so the hint is in place on the first painted frame and never fades in on opening. `--menu-more` is a registered `@property` so the mask animates: 160 ms out (the base rule) and 490 ms back in (the `has-more` rule), none under reduced motion. `scroll-padding-block-end` on the list while the hint shows keeps a row scrolled into view out of the fade. No new z-index: the pill is positioned after the list in the card and paints above it.

Removed from `PopupMenu` and `.fs-menu`:

```ts
    this.panel = el('<div class="fs-menu" role="menu" hidden></div>');
    this.panel.addEventListener('scroll', () => { if (this.panel.scrollTop !== this.subTop) this.closeSub(); }, { passive: true });
    this.panel.textContent = '';
      if (item === '-') { const s = el('<div class="fs-menu-sep"></div>'); this.seps.push(s); this.panel.appendChild(s); continue; }
        this.panel.appendChild(node);
      this.panel.appendChild(node);
    this.subTop = this.panel.scrollTop;
    this.panel.scrollTop = 0;
```

```css
.fs-menu { position: fixed; min-width: 232px; max-height: calc(100vh - 8px); padding: 6px; overflow-y: auto; overscroll-behavior: contain; border-radius: var(--radius-xl); }
```

## 141. Menus opened at a point keep under the menu bar, take the cap and show the hint · _v0.67.0, logged 2026-11-30 (ui/menu.ts barFloor, PopupMenu.openAt)

kind: fix · logged: v0.67.0 · 2026-11-30

FORM-MENU-OVERLAP-FIX 1.2.0, section 3b. formpdf has no right-click menu of its own (the only `contextmenu` listener is the one on the menu card that stops the browser's menu); its point-anchored menus are the three standalone `PopupMenu`s of the workbench, all opened with `openAt`: the Open menu (`openMenu`, under its button), the page layout menu (`layoutMenu`, from `rc.top - 6`, so it relies on the flip above its button) and the workspace menu (`wsMenu`, which grows with every saved workspace). `openAt` clamped their top to 4 pixels from the window top, with only the stylesheet's `calc(100vh - 8px)` as a cap, so a long one could cover the bar. The agent dock's own menu (`dock/`, the family's shared module) is placed by its own stylesheet inside the dock and was left alone.

`openAt` now sets `floor` to `barFloor()`, the bottom of `.fs-menubar` plus 4 (4 when the bar has no height, as under the macOS system menu), sets `max-height: menuCap(floor)` while the panel is hidden and before it is measured, keeps its pointer-corner placement (below and right of the point, flipped above or left when there is no room) but never puts its top above the floor, and runs `showMore(true)` before it is shown. Its submenus take the same floor and cap through `openBeside`.

Removed from `openAt`:

```ts
    const top = Math.max(4, Math.min(fitsBelow ? y : y - h, window.innerHeight - h - 4));
```

## 142. The dock opens on Claude Code, the top bar's Claude Code and Terminal buttons each toggle their own tab, and every agent program can be installed · _v0.67.1, logged 2026-12-10 (app.ts AGENT_NAMES, INSTALL_LABELS, dockWasOpen, claudeFirstUntil, agentNow, installAgent, claudeMissing, openDock, claudeTab, terminalTab, dockCmds, the capture keydown listener; dock-adapter.ts DockHooks.claudeFirst, DockHooks.missing, terminal.list, terminal.open; ui/icons.ts claudeCode; pdf/workbench.ts the top bar Claude Code button, the terminal case, the Window menu; automation/catalogue.ts WINDOW_ONLY; ui/i18n/*.ts six strings)

kind: fix · logged: v0.67.1 · 2026-12-10

The owner's report: the Claude Code button beside the Terminal button in the top bar was wrong, the dock should open on Claude Code, and each agent program needs an install command on macOS, Windows and Linux.

What was wrong with the button: it drew `agent` from ui/icons.ts (a prompt with a sparkle), while the dock, its tabs and its guide call Claude Code "the robot button" and draw the robot. It now draws `claudeCode`, the dock's robot redrawn in this icon set's stroke. Its click goes to `claudeTab`: it hides the dock when Claude Code is the tab in front, opens Claude Code otherwise, and offers the install when Claude Code is missing. The Terminal button ran `view-agent-dock`, which only toggled the dock on whatever tab it held; it now runs the new `view-terminal`, which does the same for the shell tab.

Claude Code first: the dock module (shared, hashed in dock/MANIFEST.json) seeds a shell when it opens with no tabs, and has no option for another kind. formpdf keeps the module as it is and answers that one seed from the adapter: while `claudeFirst()` is true (set for 8 seconds by `openDock` when the dock opens with no tab, and at load when the dock was left open), `terminal.open('shell')` opens Claude Code instead and falls back to a shell when that fails, then `missing('claude')` offers the install if the status says it is not there. A listed tab clears the flag, so a reload that finds running tabs adopts them as before. Going through the seed keeps the opening exactly as it was for the shell, with nothing drawn in between. Mod+J is taken in the window's capture listener before the module's own, so the shortcut and Window > Show agent dock both go through `openDock`. The first-run guide still opens on Chat, its own first step.

Install: `agent-install-claude`, `-codex`, `-cursor` and `-antigravity` (palette and the Window menu, window only, not offered to agents) ask in a confirmation that shows the program's install line for this system, read from `/api/agents/status`, and then open the dock on a tab running it, through the adapter as the kind `install:<program>` (backend HASHOUT 141). Six strings are new in every table: the four labels, which are also the confirm button, and the two sentences, which use `tf` with the program's name.

Checked under 4x CPU and network throttling in Chrome against the engine from source, with a stand-in `claude`: Ctrl+J opens the dock on a Claude Code tab started with formpdf's arguments; Ctrl+J again hides it; the palette's Install Codex shows its confirmation with `npm install -g @openai/codex`; with the Alice demo open, Terminal opens a shell tab in front, Claude Code brings its tab to the front, and a second Claude Code click hides the dock; cumulative layout shift 0 through all of it. With no stand-in this machine's real Claude Code started on its first-run screen. Not checked: the missing-program path end to end (this machine has Claude Code), Windows and macOS.

Removed from `dockCmds` and the keydown listener (app.ts), the top bar and the click switch (workbench.ts):

```ts
    { id: 'view-agent-dock', label: 'Show agent dock and terminal', keys: ['Mod+J'], words: ['terminal', 'shell', 'console', 'dock', 'agent'], run: () => dock.toggle() },
    { id: 'agent-claude-code', label: 'Claude Code in the dock', keys: ['Shift+Mod+J'], words: ['claude', 'agent', 'ai', 'terminal'], run: () => void dock.show('claude') },
    if (!isDockCombo(e) || !(e.shiftKey || e.altKey) || anyDialogOpen()) return;
<button class="fs-tt-btn fs-agent-btn" type="button" data-a="claude" title="Claude Code" aria-label="Claude Code">${icon('agent', 16)}</button>
      case 'terminal': this.cmds.run('view-agent-dock'); break;
```

## 143. Open from and save to NetDocuments · _v0.68.0, logged 2026-12-10 (ui/connect.ts new; ui/netdocs.ts new; styles/connect.css new; index.html the stylesheet; app.ts ndOpen, connectCmds, noteEcho, hooks.doc; pdf/workbench.ts saveThrough, the File and Open menus; automation/catalogue.ts GROUPS, WINDOW_ONLY; ui/i18n/*.ts 29 strings)

kind: feat · logged: v0.68.0 · 2026-12-10

`ConnectAccount` (ui/connect.ts) is the sign-in row every connected service shares: not set up (the engine's sentence), signed out (an optional field such as the region, and Sign in), waiting (Waiting for you to sign in in your browser, and Cancel; when the browser did not open, an Open the sign-in page link in the same row), and signed in (who, and Sign out). It polls the engine every 1.5 seconds while a sign-in waits and cancels it when the dialog closes. Every state is one row of 36 pixels, so the dialog never changes height when the sign-in comes back: an earlier draft showed the fallback address as its own paragraph and the dialog moved (layout shift 0.035 under throttling), and the region field above the button made the signed-out row taller than the others.

`NetDocsDialog` (ui/netdocs.ts) has two modes. Open: region (remembered), Sign in, then Cabinet (remembered), a search box searched 350 ms after typing stops, and a list of fixed height (260 px) patched with `patchList`, each row with its date and Open; Open fetches the PDF and the window opens its path, so recents, Save and everything else treat it as a file on disk. Save: the engine's `/api/netdocs/link` decides what Save means for this PDF, a new official version with an optional note, a check-in for one opened through ndOffice, or adding it to a chosen cabinet; the button says which. The save itself goes through the workbench's new `saveThrough(send)`, which does what Save does before writing (refuse while redaction marks wait, apply a pending reorganization, flush the working copy) and marks the PDF saved only when `send` answers true.

Commands `netdocs-open` (Home's palette, File, and the Open menu in the top bar) and `netdocs-save` (File, enabled with a PDF open) are window-only and grouped under File for agents' catalogue. On Windows, opening a PDF whose path is in ndOffice's Echo folder shows a note once per document saying to use File > Save to NetDocuments when done (`noteEcho`, one `/api/netdocs/link` per newly opened PDF, Windows only).

The class prefix is `fs-conn-`: the first draft used `fs-cx-`, and `.fs-cx-row` already exists for the content-edit panel, whose grid overrode this row's flex.

The 29 new strings are in every table; parity stays at 104 missing per language. The toast for an ndOffice PDF without a document number starts with "Saved in place." because the key reader skips strings that start in lower case.

Checked in Chrome under 4x CPU and network throttling, against the engine from source with a stand-in NetDocuments: signed out, Sign in, the sign-in page in a second tab, signed in with the cabinet and its PDF listed (layout shift 0 through the sign-in), Open, then Save to NetDocuments showing the new-version text, with a note, toasting Saved a new version in NetDocuments; and with the loan demo open, Save to NetDocuments offering the cabinet and toasting Added to NetDocuments (layout shift 0). tsc and the build pass. Not checked: Windows and the Echo note, the not-set-up state in a real build.

## 144. Send for signature with DocuSign · _v0.69.0, logged 2026-12-10 (ui/docusign.ts new; styles/connect.css the DocuSign rows; app.ts dsList, docusign-send, the fs-run-command listener; pdf/workbench.ts readyCopy, the File menu; tools/certsign.ts Send with DocuSign; automation/catalogue.ts GROUPS, WINDOW_ONLY; ui/i18n/*.ts 26 strings)

kind: feat · logged: v0.69.0 · 2026-12-10

`SendDialog`: the shared sign-in row, Signers (name and email per row, Add a signer, Remove while more than one), Subject (Please sign: and the file's name), Message, and Where people sign. Place the signature fields here lists the PDF's places (a fixed 150-pixel list) with a signer for each, guessed as signature fields in turn across the signers and everything else to signer 1 until the person picks; Place them in DocuSign shows a sentence in the same reserved box instead, so switching never changes the dialog's height. The places come from a flushed copy (`readyCopy`, the workbench's new method that does what Save does before writing and marks nothing saved), read when the dialog opens; a PDF with none switches to Place them in DocuSign and says why. The primary button reads Send for signature or Continue in DocuSign and keeps a 200-pixel minimum width so the footer does not move when it changes. When the engine cannot open the browser, the window opens DocuSign's page itself.

`EnvelopesDialog`: the sign-in row and the envelopes sent from formpdf with their status and date; Open signed copy for a completed one opens the signed PDF in the window, Continue in DocuSign for a draft. Refresh asks again.

`patchList` calls `create` alone for a new row, so each list here fills a new row in `create` through the same function `update` uses; the first draft left new rows empty.

Commands `docusign-send` (File, enabled with a PDF open) and `docusign-envelopes` (File and Home's palette), window-only. Fill Forms and Sign > Request signatures, which already prepares one signature field per signer, gets Send with DocuSign; the tool has no command runner, so it sends `fs-run-command` with the id and app.ts runs only `docusign-send` from it.

26 new strings in every table; parity stays at 104 missing per language. Statuses and field kinds go through `t()` before they are joined with a date or a page.

Checked in Chrome under 4x CPU and network throttling against the engine with a stand-in DocuSign and the loan demo: sign-in (layout shift 0), two signers, the five places with their signers, Send for signature and its toast, the envelope's tabs where the fields are; then Place them in DocuSign opening the sender page in a new tab; then DocuSign envelopes listing both as Completed and Open signed copy asking to save the unsaved demo first, as opening any PDF does. Layout shift 0 overall after the reserved box and the button width. Not checked: Windows, macOS, DocuSign itself.

## 145. The shared dock is 2.3.1: Grok, Install buttons and Claude Code first in the module itself · _v0.70.0, logged 2026-12-11 (dock/ from the family's 2.3.1; dock-adapter.ts terminal.open; backend/tests/test_agent_manifest.py)

kind: feat · logged: v0.70.0 · 2026-12-11

Every file of `frontend/src/dock/` is the family's 2.3.1, `MANIFEST.json` and `CONTRACT.md` included. 2.3.0 adds Grok to the module's program list, Install buttons for a program that is missing (shown only when the adapter gives `install`) and Claude Code as the first tab when the dock opens with none; 2.3.1 gives the Install buttons the adapter's `classes.button` too. The manifest test expects 2.3.1.

Claude Code first is now the module's own: when the dock opens with no tab it opens Claude Code if it is installed, and a shell otherwise. The adapter's answer to the shell seed from entry 142 (open Claude Code in place of the shell while `claudeFirst()` holds) would now turn a New terminal pressed in those 8 seconds into a second Claude Code tab, so the seed only asks `missing('claude')`, which offers the install when Claude Code is not there, and the shell opens as asked. A listed tab still clears the flag.

Removed from `terminal.open` (dock-adapter.ts):

```ts
        if (kind === 'shell' && o.claudeFirst()) {
          try {
            return record(await call('POST', '/api/claude/open', { cols: size.cols, rows: size.rows }));
          } catch {
            o.missing('claude');
          }
        }
```

## 146. Grok is the fifth agent program in the dock, Preferences and every sentence that named four · _v0.70.0, logged 2026-12-11 (dock-adapter.ts OwnKind, PROGRAMS, record, tabs, terminal.open, agentStatus; ui/app-dialogs.ts the Grok program field, Provider, the install note, Welcome; ui/home.ts the Agents row; tools/assistant.ts; tools/access.ts; automation/command-meta.ts pdf-agents, home-agents; ui/i18n/*.ts eight strings)

kind: feat · logged: v0.70.0 · 2026-12-11

The adapter's own kinds are `antigravity` and `grok` (`OwnKind`); `tabs().builtin` lists `grok`, `agentStatus()` reports it from `/api/agents/status`, and `terminal.open('grok')` goes to `/api/agents/open` like the other programs. The module draws the Grok button and its More agents row itself (dock 2.3.0). Preferences, Agents has a Grok program field (`grokBin`, sealed like the others).

Six English sentences that named Claude Code, Codex, Cursor and Antigravity now name Grok after them. They are keys of the language tables, so each changed in place in all 23 full tables (es-MX and fr-CA hold none of them): German by hand, the rest by a script that put Grok after Antigravity with the list's own separator and conjunction, and by hand-written replacements where the names take case endings or particles (Hungarian `a Groknak`, `Grokban`, `a Grokot`; Finnish `Grokille`, `Grokissa`, `Grokin`; Turkish `Grok'a`, `Grok'ta`, `Grok'u`; Korean `Grok을`). Every line was read back. "Grok program" is new in every table, and "Grok" (the dock's own word for the tab, which the parity check reads from the module) is in every table as the name it is, so the parity count stays where it was (104 missing, the same as 0.69.0).

## 147. The dock's own Install buttons run the install route, and Grok can be installed from the menus · _v0.70.0, logged 2026-12-11 (dock-adapter.ts install, terminal.open; app.ts AGENT_NAMES, INSTALL_LABELS, installAgent; automation/catalogue.ts WINDOW_ONLY; pdf/workbench.ts the Window menu; ui/i18n/*.ts Install Grok)

kind: feat · logged: v0.70.0 · 2026-12-11

Dock 2.3.x draws an Install button for a missing program in its More agents row and in Claude Code's not-installed note when the adapter gives `install(kind, { cols, rows })`. The adapter's `install` posts `{kind, cols, rows}` to `/api/agents/install` (backend entries 141 and 150) and returns the tab's record; the module shows the tab, says it is installing, asks `agentStatus()` again when the tab ends and opens the program when it is there. One click runs it; the command is the first thing the tab shows.

Entry 142 reached the same route through `terminal.open` with the kind `install:<program>`, which the module did not know about. That path is gone: the palette's and Window menu's Install commands still ask first and show the line, then call the module's own `dock.install(kind)`, so a menu install and a button install are one thing (one at a time, the same reopen at the end). `agent-install-grok` is new, window only like the others, in the palette and the Window menu, and "Install Grok" is in every language table (Turkish `Grok'u yükle`, the rest from each table's own "Install Antigravity").

Removed from `terminal.open` (dock-adapter.ts) and `installAgent` (app.ts):

```ts
        if (kind.startsWith('install:')) return record(await call('POST', '/api/agents/install', { kind: kind.slice(8), cols: size.cols, rows: size.rows }));
    await dock.program(`install:${kind}`);
```

## 148. The applications menu notice and its setting · _v0.70.0, logged 2026-12-11 (ui/desktop-entry.ts new; ui/toast.ts toast; app.ts startApp; ui/app-dialogs.ts the Applications menu group, show; styles/app-dialogs.css .fs-prefs-group[hidden]; ui/i18n/*.ts three strings)

kind: feat · logged: v0.70.0 · 2026-12-11

The shell's `desktop_entry_status` (backend entry 152) is asked once at start, only inside the desktop app on Linux; elsewhere nothing is asked. When this start added the entry, one toast says "FormPDF was added to your applications menu. You can remove it now or turn this off at any time in Preferences." with a Remove button, held 15 seconds. The family's text says Settings; formpdf's settings are Preferences, so the notice names them. The toast is the app's own: `toast` takes an optional action, drawn with the `.fs-dlg-toast` styles that were already in app-dialogs.css, and the button runs it and lets the toast go.

Preferences, General has an Applications menu group with "Add to the applications menu (AppImage)". It is hidden unless this is an AppImage, which is known from the status asked at start, so the group is shown or hidden before the dialog opens and nothing moves. Unticking removes the entry and its icons; ticking writes them again. `.fs-prefs-group[hidden]` makes the group's `display: flex` give way to `hidden`. The three strings are in every language table, each naming Preferences by its own table's word.

## 149. The family's 26 themes, FORM-DARK and the FormPDF accent for new users, and readable text on the accent · _v0.70.0, logged 2026-12-11 (ui/themes.ts THEMES, DEFAULT_THEME, DEFAULT_ACCENT, SAVED_THEME, SAVED_ACCENT, RETIRED, accentInk, readChoice, applyTheme, themeSwatchesHtml; index.html the first-paint script; ui/app-dialogs.ts ACCENTS; styles/tokens.css --accent-contrast, :root[data-oled="black"]; styles/app-dialogs.css; styles/panels.css; styles/tools.css; ui/i18n/*.ts four theme names)

kind: feat · logged: v0.70.0 · 2026-12-11

The Form family offers 26 themes in every app. FormPDF's 13 own themes stay (90s, Duck, Pro Dark, Pro Medium Gray, Pro Light Gray, Pro Light, Classic, Solarized Dark, Adwaita Light, Adwaita Dark, Breeze Dark, Soft Light, Soft Dark), and 13 come from the family set: FORM-DARK (new, FormPortal's AMOLED greys), Studio Dark, NodeMode Dark, Light, GitHub Dark, Midnight Blue, Forest, Sand, AMOLED Black, and the new Paper, Mist, Sage and Blossom; 13 of the 26 are light. The family's dark themes after those, Ember, Violet Haze, Slate, Mono Ink, Deep Ocean, Rose Noir, Terminal Green and High Contrast, leave the picker (`RETIRED`) but stay in `THEMES` and the first-paint profiles, so anyone who saved one keeps it, and the picker shows that one too for them. Graphite, Dusk, Fjord, Aurora and Cocoa are not added.

New users (nothing saved) get FORM-DARK and FormPDF's hue `#ff5d7a`, first among the accent swatches. Saved choices read exactly as before: no storage version changed, and a saved record that lacks a theme or an accent falls back to what that meant when it was saved, Studio Dark and `#f97316` (`SAVED_THEME`, `SAVED_ACCENT`), as does an appearance-2 record with the old lavender. The first-paint script in index.html decides the same way, so nothing flashes.

Text drawn on the accent uses `--accent-contrast`, black or white by contrast from `accentInk()`, set by `applyTheme` and by the first-paint script. formpdf already uses `--accent-ink` for accent-tinted text, so the family's name was not free. It is used by the active Preferences rail tab, the "Add as tab" chip and the accessibility tag-order numbers, the elements filled with the accent; primary buttons are the light call-to-action colour, not the accent. The order numbers named `--text-on`, which no stylesheet defines, so their text fell back to the inherited colour; they read the contrast colour now.

AMOLED Black takes the family's values and sets `data-oled="black"` (FORM-DARK sets `data-oled` with no value and keeps its greys). Under it fields, the raised surface, group heads, the inner panel surface and the Preferences groups are `#000000` as well, so every background and panel is true black; controls keep their hover greys.

Checked in headless Chromium at 1440 by 900 against the engine: a new profile opens FORM-DARK with `#ff5d7a` and black text on the accent, 26 swatches; a saved Deep Ocean with `#2a4bd7` stays, white text on it, 27 swatches for that person; a saved Studio Dark with orange stays; an appearance-2 Light with the old lavender shows Light with orange; AMOLED Black leaves no non-black panel of any size in Home or Preferences but the rail buttons.

## 150. The interface size, applied before the window paints · _v0.70.0, logged 2026-12-11 (ui/ui-scale.ts new; main.ts; index.html the first-paint script; src-tauri/src/ui_scale.rs new; src-tauri/src/main.rs on_page_load, invoke_handler; src-tauri/build.rs; src-tauri/capabilities/default.json)

kind: feat · logged: v0.70.0 · 2026-12-11

`ui/ui-scale.ts` and `src-tauri/src/ui_scale.rs` are the family's files, unchanged. In the desktop app the size is the web view's own page zoom: text stays sharp, each monitor's system scaling still applies on top, and `ui-scale.json` in the app's config folder holds the value. The builder's `on_page_load` applies it to every web view as its page loads, so the window never paints at the wrong size; the splash, a fixed 360 by 200 window, is left at its own size. `ui_scale_get` and `ui_scale_set` are in the build manifest and the capability, with `core:webview:allow-set-webview-zoom`.

In a browser tab the size is CSS `zoom` on the root, kept in `formai.uiScale`. `main.ts` calls `bootScale()` before anything else, and the first-paint script in index.html sets the same zoom before the stylesheets load, so the page does not paint at 100% first; inside the desktop app it leaves zoom alone (the shell has done it). FormPDF had no interface scale before, so there is nothing to carry over.

Checked: `cargo check --locked` with no warnings, `tsc --noEmit`.

## 151. Interface size in Preferences, the View menu and the palette · _v0.70.0, logged 2026-12-11 (ui/app-dialogs.ts the Interface size group, syncScale, show; app.ts scaleCmds, homeCmds, startApp; pdf/workbench.ts the View menu; automation/catalogue.ts WINDOW_ONLY; styles/app-dialogs.css .fs-dlg-scale; ui/i18n/*.ts six strings)

kind: feat · logged: v0.70.0 · 2026-12-11

Preferences, Interface has an Interface size group: the presets 75, 90, 100, 110, 125 and 150% as a segmented row (the same control as Units) and a Custom size field in percent, 50 to 200, which snaps to the clamped value on change. Both follow the `formai:ui-scale` event, so a change from the menu shows in an open dialog, and opening Preferences asks the shell for its value first (`syncScale`), because in the desktop app the engine's port, and so the page's storage, changes from start to start.

Ctrl or Cmd `+`, `-` and `0` already zoom the PDF (Zoom in, Zoom out and Fit width, and the reading view's text size), so the interface commands take no keys and no `scaleChord`: View has Interface Zoom In, Interface Zoom Out and Interface Actual Size after the PDF zoom items, and the palette has them on Home and in the workbench. They are window only, like the dock's commands: the size is the person's choice, not PDF work for an agent. Six strings are new in every table.

Checked in headless Chromium at 1440 by 900 with the size at 75, 100 and 150%: Home, Preferences and the workbench with the loan demo and the dock open have no horizontal scroll, and the root zoom is set before the first paint. At 150% the window is 960 CSS pixels wide, and two things crowd that are the same at 100% in a 960-pixel window: the tab strip ran under the All tools button (fixed in the small-fixes commit) and the Edited chip meets the undo button (in the sprint's bug log).

## 152. Home's side panel header reads FormPDF by nodemode.ai, and its Agents row shows all five names · _v0.70.0, logged 2026-12-11 (ui/home.ts the brand and the Agents row; styles/shell.css .fs-home-brand-text, .fs-home-nav-item.is-wrap)

kind: fix · logged: v0.70.0 · 2026-12-11

Home already had FormDeck's side panel header, the mark, "formpdf" and "by nodemode.ai" on one line, which in the 220-pixel panel broke into "by" and "nodemode.ai" on two. It now follows FormDeck's own: the mark, the product name FormPDF, and "by nodemode.ai" under it, neither wrapping, marked `translate="no"` so the page translator leaves the names alone. The Agents row (`is-wrap`) wraps instead of cutting the names off: "Claude Code, Codex, Cursor, Antigravity, Grok" takes two lines at 100% and 150% and one at 75%. About already shows the version from `version.ts`, in the About dialog and Preferences.

Checked in headless Chromium at 75, 100 and 150%: the header on two lines, the Agents row whole with no overflow.

## 153. The tab strip no longer runs under the All tools button · _v0.70.0, logged 2026-12-11 (styles/pdf.css .fs-pdfwb-tools > .fs-ws-btn)

kind: fix · logged: v0.70.0 · 2026-12-11

The workbench's tab strip scrolls sideways and keeps 140 pixels of padding at its end for the All tools button, which sits in the same grid cell. Padding in a scroller is at the end of the scrolled content, not at the edge of the box, so in a window narrow enough for the tabs to scroll (about 1000 CSS pixels, which an interface size of 150% reaches in a normal window) the tabs ran under the button and their names showed through it: "All tools" and "Assistant" drawn on top of each other. The button now sits above the strip (`--z-local-2`) with the strip's own surface around it, a fade on its left and a solid band over the gap on its right, so the tabs pass under it unseen and stay reachable by scrolling.

Checked in headless Chromium: at 150% in a 1440-pixel window and at 100% in a 1000-pixel window the button reads cleanly over the scrolled tabs.

## 154. The window claims its key, signs its picture and file URLs, and Always no longer allows every agent · _v0.68.0 on fix/mcp-standard, released in v0.71.0, logged 2026-12-09 (io/window-key.ts rewritten; io/signed-url.ts new; pdf/api.ts fileUrl, renderUrl, previewUrl, images; tools/content.ts under; tools/richtext.ts docFace; ui/chat-pane.ts images; pdf/plugins.ts window.js import; dock-adapter.ts SETTLE_MS, changed, consent.answer, strings.consentAlwaysAll; live/socket.ts connect; tests/window/test_window.py)

kind: fix · logged: v0.68.0 · 2026-12-09

This entry was 142 on the branch that carried it (pull request 22); main used 142 to 153 meanwhile, so it took the next number when 0.70.0 was merged into that branch.

The engine no longer hands its window key to the first caller (backend entry 153). `loadWindowKey` takes the desktop shell's injected key, or the key it remembered in sessionStorage if `/api/window/ticket` still accepts it, or claims with the `#claim=` code from the address. The code is removed from the address with `history.replaceState` at once and from sessionStorage after the claim answers; a remembered key that fails is forgotten, never retried. `window.fetch` is wrapped so every same-origin `/api/` request carries the key header after the key has loaded. Then the window fetches the engine's signing key.

Elements that load URLs themselves (img, FontFace, dynamic import) cannot send a header, so `signedUrl` appends `fpx` and `fps` (the formshot design: HMAC-SHA256 over expiry, decoded path and sorted query, synchronous so it works in the same places a string URL did). Signed: page renders and previews, the file (pdf.js and downloads), extracted picture URLs from `images`, web fonts, the text-under image, chat pictures and plugin window scripts. The expiry is on 15 minute steps, so a URL stays stable for caching.

The consent dialog's Always no longer calls `setAccess('allowed')`: it answers allowed without once, and the engine keeps that tool allowed in memory. The label says so: `consentAlwaysAll` is overridden to "Always allow this tool, for any outside agent, until {app} restarts". The adapter keeps the dock's labels in English, so no translation tables change. An answer within 1 second of the queue changing is not sent; the question is shown again, so a click meant for one question cannot land on the next and none is lost. After the live socket reconnects (an engine restart), the window fetches the signing key again so new picture and page URLs load. The shared `dock/` folder is not touched.

The window test opens the engine with a claim code and the page with `#claim=`.

## 155. The Agents dialog's setup lines start the stdio bridge, and Grok has its own · _v0.71.0, logged 2026-12-11 (ui/app-dialogs.ts SETUP; ui/i18n/*.ts one string; docs/MANUAL.md Setup)

kind: fix · logged: v0.71.0 · 2026-12-11

Since the MCP standard (backend entry 153) `/mcp` answers 403 unless the caller sends formpdf's agent key or a tab token. The Claude Code, Codex and Cursor lines in the Agents dialog, and the same three in the manual, still pointed the program at `http://127.0.0.1:8198/mcp` with no key, so anyone who followed them got a server that refused every call. Each now starts `/path/to/formpdf/formpdf mcp`, the stdio bridge that reads the key and starts the engine when needed, as the Claude Desktop line already did: `claude mcp add --scope user formpdf -- ... mcp` (what `agents install` runs), a Codex table with `command` and `args`, and a Cursor entry with the same two. The `(u)` parameter is left on the type because the dialog still passes the address to every line.

A sixth tab, Grok, shows the table for `~/.grok/config.toml` (backend entry 155) with the note "Add this table, then restart Grok.", which every table has, made from that language's Codex sentence with the name changed (Hungarian Grokot, Turkish Grok'u, Korean Grok을). Parity stays at 104 missing per language.

With six tabs the segmented row's equal shares (`flex: 1`, `min-width: 0`) were narrower than "Claude Desktop", which ran into the row's border at an interface size of 150%. `.fs-dlg-tabs button` is now `flex: 1 0 auto`: each tab is at least as wide as its words and the spare width is still shared; below 760 pixels the row already scrolls.

Checked: `tsc --noEmit` clean, `setup/i18n.py parity` unchanged (104 missing per language). In Chrome under 4x CPU and network throttling against the engine from source, the Agents dialog at 1440 pixels and 150% and at 800 pixels and 100%: six tabs, every name whole, the Grok tab shows the table and its note.

## 156. The workbench's top bar has a narrow layout, and below 860 pixels its menus fold into one button · _v0.71.0, logged 2026-12-11 (styles/pdf.css .fs-pdfwb-title container, .fs-pdfwb-doc, .fs-pdfwb-edited, the three @container fs-wbtitle blocks; styles/shell.css .fs-menu-fold, .fs-menu-btn:focus-visible; ui/menu.ts MenuBar foldBtn, foldMenu, openFold, isOpen, close; ui/icons.ts menuBars; pdf/workbench.ts the Save button)

kind: fix · logged: v0.71.0 · 2026-12-11

The report: below about 980 CSS pixels of window width, which an interface size of 125 to 150% reaches in a normal desktop window, the Edited chip overlapped the Undo button and the menu bar ran into the document's name. Measured at 1440 pixels and 150%: the menu bar ended at 693, the chip spanned 692 to 765 and Undo began at 752. The title bar is a four-column grid whose brand, menu bar and actions columns are `auto`, so only the document column shrinks; at 0 wide its chip still painted over both neighbours. The brand (80), menus (358) and actions (452) need 926 pixels before the document gets any.

The title bar is now a size container (`container: fs-wbtitle / inline-size`). A container query, not a media query, because in a browser the interface size is CSS `zoom` on the root, which media queries do not see; a container query does, and the desktop app's page zoom changes both. Tiers by the bar's own content width (its padding, and the caption buttons' padding on Windows and Linux, already taken off):

- 1100 or less: the brand's name and the View only label go; their icons stay (about 126 pixels back).
- 860 or less: the seven menu buttons go and one button with three bars, "Main menu" (a string every table has), opens a menu whose rows are File, Edit, View, Tools, Extensions, Window and Help, each opening its own items beside it. It is the same `PopupMenu` with `SubMenu` rows the menus already use, so labels, shortcuts, checks and disabled states are the commands' own. Escape, a click outside, a window resize or blur close it, and `MenuBar.isOpen` counts it, so the workbench's Escape handling needed no change. A keyboard press (a click with `detail` 0) opens it too.
- 600 or less: the document's name and the Save label go; the Edited chip stays. Save keeps "Save" as its title and accessible name, which it did not have before.

At every width `.fs-pdfwb-doc` clips what does not fit and the chip does not shrink, so the chip can disappear at an extreme width but never lies over a button again. Nothing is built or rebuilt by width: the fold button is made once with the bar and CSS alone shows one or the other, so a resize repaints and moves nothing else.

Checked in Chrome against the engine from source with the loan demo open (Edited showing), under 4x CPU and network throttling: at 1440 pixels and 150% the menus end at 602, the chip spans 756 to 828 and Undo starts at 846; at 1280 and 125%, 980, 860, 800 and 600 at 100% nothing overlaps. At 860 the folded menu lists the seven menus, File opens beside it, Escape closes both, and opening it shifted nothing (layout shift 0 after the page had settled). At 1440 and 100% the bar is as it was. Not run in the desktop app.

## 157. The window inside the Android app · _v0.72.0, logged 2026-12-14 (io/android.ts onAndroid, androidSave, androidShare, androidPrint, __formpdfAndroidDone; pdf/api.ts writeTo; pdf/printjob.ts printBlob; app.ts dockCmds, the dock key handler)

kind: feat · logged: v0.72.0 · 2026-12-14 · closes nodemode-dev/formPDF#27

In the Android app the window is the browser build in a WebView, with `window.FormpdfAndroid` added by the app; `onAndroid()` is that object's presence, so nothing changes in a browser or in the Tauri window. An Android WebView cannot download a `blob:` address and has no `showSaveFilePicker` or working `window.print()`, so those three go through the app: the blob is written to the engine first (`/api/pdf/write`, which puts it in `Formpdf/Exports`), then the app gets the path and a token. It checks the path is inside its own `Formpdf` folder and the calling page is the engine's, opens Android's save sheet (`ACTION_CREATE_DOCUMENT`), the share sheet or the print system, and answers through `window.__formpdfAndroidDone(token, label)`, which settles the waiting promise. An empty label means cancelled; `writeTo` turns that into `Quiet`, so a cancelled save shows no error, as a cancelled save picker does on a computer. A saved file is deleted from Exports once it is copied out; a shared or printed one stays, because the receiving app reads it later.

The dock runs agent programs and shells the device does not have, so on Android it is never mounted (an unmounted dock also never opens itself for its first-run guide), its commands stay registered, so menus and the palette keep their order, but each is disabled with the existing "Not available right now" reason, and the dock shortcut does nothing. `startApp` puts `fs-android` on the root element before anything is shown, and one rule in `styles/pdf.css` hides the top bar's Claude Code and terminal buttons under it, the same buttons the view-only mode hides, so they are never drawn and nothing moves. No new interface string was added, so `setup/i18n.py parity` is unchanged.

The opening path needs nothing new: the app passes files as `?open=` on the first load and later through `window.__formpdfOpen`, exactly as the desktop shell does (entry 1).

Save says "Saved to" with the name Android gives back, not "Downloaded" (`pdf/workbench.ts` save).

Checked with `npm run build`, then in Chrome against the engine started by `formpdf_android.start` from the staged Android tree (the Android package set at the same versions on Linux), with a stand-in `FormpdfAndroid` that records its calls and the WebView's lack of `showSaveFilePicker`: Save handed `Formpdf/Exports/alice.pdf` as `application/pdf` to `save`, Print in the Print tab handed `formpdf-print.pdf` to `print`, Ctrl+J opened nothing, and no console errors. Under 4x CPU and network throttling a per-frame probe saw no dock and no Claude Code or terminal button at any moment of the load. Not run in an Android WebView on a device: this session had no device or emulator.

## 158. The workbench below 1024 pixels: the page and the panel each get their own column · _v0.72.0, logged 2026-12-14 (styles/pdf.css the max-width 1023px block)

kind: fix · logged: v0.72.0 · 2026-12-14

Below 1024 pixels the narrow rules drop the workspace's named areas and set `grid-area: auto` on every child with `.fs-pdfwb-main[data-ws] > *`, but the workspace rules `.fs-pdfwb-main[data-ws] > .fs-pdfwb-center` and `> .fs-pdfwb-panel` name `ws-c` and `ws-p` with one more class of specificity, so they won. With no areas defined those names made implicit tracks, and the page and the panel landed in the same cell under an empty row: on a desktop window between 980 and 1023 pixels, and on every tablet held upright, the page sat in the bottom corner. The narrow rule now names the centre and the panel too, so it wins by order, and the page takes the free column with the panel beside it (or the page alone below 720 pixels, as before).

Checked in Chrome with the Alice demo open: at 800 by 1100 the page is 508 pixels wide with the panel's 292 beside it, at 1000 by 700 the same at 708 and 292, at 412 by 860 the page alone. Wider windows are unchanged, since the rule is inside the media block.

## 159. A one-page PDF prints on one sheet · _v0.73.0, logged 2026-12-15 (pdf/printjob.ts printBlob; styles/pdf.css the @media print block)

kind: fix · logged: v0.73.0 · 2026-12-15 · closes nodemode-dev/formPDF#30

The print path renders each sheet of the print PDF to a JPEG and prints the images with `@page` set to the sheet's size and no margin. Each image was `width: 100%; height: auto`, so its height came from the picture's own proportions, and the canvas takes `Math.floor` of the width and of the height separately. For A4 at 200 dpi that is 1653 by 2338 pixels for 1653.6 by 2338.6, which is a hair taller than the page: at the printed width the image stood about 0.07 pt taller than the sheet, the block holding it overflowed, and the printer started a second, blank page (the Traditional Chinese invoice in the evidence was A4). Each page's size is now taken once, in whole hundredths of a point from the page's own viewport. The sheet uses exactly that size (`@page`, plus a named `@page fs-sheet-N` per distinct size, which each image selects with `page:`, so mixed sizes print one per sheet), and the image is given that size minus one hundredth of a point in each direction as explicit `pt` width and height. Both numbers come from the same integers, so no engine's rounding can make the image taller than its sheet, and nothing depends on how an engine treats `vh` or `aspect-ratio` in print. An earlier draft of this fix used `aspect-ratio` with `max-height: calc(100vh - 1px)`; review asked for the exact version. The class moved from body to the root element so the print rules can cancel the browser build's CSS `zoom` on the root and any body margin. The desktop app's interface size is a webview zoom (Tauri `set_zoom`), which printing sees too, so the print sets the webview to 100% and restores the saved scale after. Checked in headless Chrome with an A4 page rendered at 1653 by 2338 pixels: the old markup printed 2 pages, the new 1.

## 160. The provider choice in Preferences > AI · _v0.73.0 (ui/app-dialogs.ts AiInfo, fillAi, aiCustom, listModels, the AI section's markup; styles/app-dialogs.css .fs-dlg-ai-remove)

The provider select keeps its place and its first two choices (Off, Your agent), then two option groups filled from the engine's list (ready-made, and the ones the person added), then Add your own provider. The groups are rebuilt only when the list's ids or names change (`aiSig`), so choosing a provider or saving a field patches values only. The Name field and the Remove button are always there and only enabled or made invisible (`visibility`, not `display`), so the form never moves when the choice changes. List models fills a datalist, which keeps typing a model possible when a server lists none or lists hundreds; it runs quietly after every provider change and with a sentence when asked. The sentence is "Models found: N" rather than a plural suffix so it translates whole.

## 161. The dock's agents, the Not found group, and the Providers and Termux tabs · _v0.73.0 (dock/agents.ts DOCK_AGENTS; dock/dock.ts the menu group, programs; dock/strings.ts; dock/icons.ts opencode, ollama, providers, termux; dock-adapter.ts tabs, PROGRAMS, agentStatus; dock-tabs.ts new; io/android.ts termux*; app.ts AGENT_NAMES, the Android gates)

Order follows the family's agent list: Claude Code, Codex, OpenCode, Grok Build, Cursor, Antigravity, Ollama. A program the engine does not find moves below the Not found heading, a single node moved with `before()` only when its state flips, so an open menu does not rebuild. The Providers tab is an app tab of the dock (mounted once, values patched), because a provider is not a terminal: it switches the provider the AI tools use and hands off to the Assistant or to Preferences > AI. On Android the dock mounts with no terminal kinds and two app tabs; `agentStatus` answers empty there so the engine never searches a PATH Android does not have. The Termux tab asks the app's bridge in order (installed, permission, which agents) and shows the two setup steps whenever a step is missing or Termux stays silent; agents it does not report are listed with their install line and no Start button, so nothing is offered that cannot run.

## 162. The window's form factor on Android · _v0.73.0 (ui/platform.ts new; main.ts startPlatform; styles/pdf.css :root.fs-form-tablet, .fs-form-phone)

`startPlatform` runs before the scale boot and the app, so the class is on the root before the first paint and the touch-sized controls never jump in. Tablet and phone raise the `--ctl-*` tokens rather than restyling components. The family contract keeps the whole menu row on Android on every form factor, so `:root.fs-android` (also set before the first paint) shows every menu button, hides the fold button the narrow desktop layout uses, and lets the row scroll sideways in its own `minmax(0, max-content)` column. The phone's single column is the layout below 720 pixels the window already has, so phone needs no rules of its own. A browser or the desktop app has no `__FORM_PLATFORM__` and gets no class.

## 163. The window's own titlebar on Windows and Linux; macOS menus only in the menu bar · _v0.73.0 (ui/caption-buttons.ts desktopTitlebar, setDesktopTitlebar, onLinux, the resize edges; ui/native-menu.ts wantsNativeMenus; pdf/workbench.ts pdf-desktop-titlebar, the View menu; styles/shell.css .fs-resize-edge)

The family titlebar is one row: app icon, menus, title, caption buttons, which the workbench header already was; what changes is that it is the default on Windows and Linux (the engine window is built without decorations there), and the only opt-out is Linux's Use the desktop's titlebar, since Windows has no desktop titlebar worth keeping and macOS never draws menus in a window. Menus in Window and Custom Title Bar are gone. The Linux choice is kept by the desktop shell (`src-tauri/src/titlebar.rs`, `titlebar.json` in the app's config folder), not by the page, because the window must be built with or without its frame before it is shown; the shell also hands it to the page as `window.__FORMPDF_TITLEBAR__` before its first script, so `CaptionButtons`' first sync only sets the page's classes and never changes the frame. On macOS `has-native-menus` is set by the pre-paint script in `index.html` beside `has-overlay-titlebar`, so the title row never lays out with the menu row first, and a failed native menu build is logged rather than answered by showing the row. An undecorated window has no system resize border on every Linux compositor, so eight fixed edges (4 px sides, 8 px corners) call `startResizeDragging`; they hide when the window is maximised. Their names are lower case in the source so the i18n parity check does not take them for words.

## 164. Vite 8.3.8 clears GHSA-p4f5-76q4-ffq7 · after _v0.73.1, no release (package.json devDependencies.vite; package-lock.json; ../demo/package.json, ../demo/package-lock.json)

GHSA-p4f5-76q4-ffq7 (critical): Vite 8.3.0 to 8.3.6 lets a dev server exposed to the network run code sent to it, so the 8.3.5 from entry 92 put CI's `npm audit` back to failing. The window's and the demo's dev servers are never exposed (`host: false` in both `vite.config.ts` files) and Vite does not ship in the app, so no user was at risk; the move keeps the family rule of zero findings. Both folders now pin 8.3.8 exactly, as they pin every dev tool: the fix landed in 8.3.7 and 8.3.8 is the newest 8.3 release, and 8.4.x was left alone so the window and the demo stay on the minor they were built and checked with. The lock files are `npm install --save-exact vite@8.3.8`'s output; they also move Vite's own dependencies (rolldown and its bindings to 1.2.19, `@rolldown/pluginutils` 1.1.2, in the window also `@oxc-project/types` 0.156.0, postcss 8.5.35 and source-map-js 1.3.0, and in both the optional wasm32 binding's entries). Checked in each folder: `npm ci` on a clean `node_modules`, `npm audit` (0 vulnerabilities) and `npm run build` pass. The demo's committed `assets/demo.js` and `demo.css` were not rebuilt in this change; release commits rebuild them, as the last three did.

## 165. The menu bar and every menu from the keyboard · _v0.74.0 (ui/menu.ts PopupMenu.items, step, enter, leave, stepBack, escape, MenuBar.key, altUp, first, open, openFold, giveBack; styles/shell.css .fs-menu-btn, .is-menu-mnemonics; styles/dialogs.css .fs-menu-item)

FormVis's rules for the bar, ported into these classes. Alt pressed and released alone puts focus on the first menu, Alt with a menu's first letter opens it, F10 opens the first one, and holding Alt underlines the letters. In an open menu the arrows, Home, End, Enter, Space, Escape, Tab and typed letters work, submenus included, and focus goes back to where it was. The menus opened by a button (Open, page display, workspaces) take the same keys and close on Escape. Where the bar is folded into one button, that button takes them. Home covers the bar, so the bar takes no key while Home shows. A pointer press, or a move with a button down, cancels the lone Alt.

## 166. Home's side panel hides and resizes · _v0.74.0 (ui/home-panel.ts homePanel; ui/home.ts; styles/shell.css .fs-home-resizer, .fs-home-nav-hide, .fs-home-nav-show)

FormDeck's panel: 232 px, 180 to 420 by dragging the seam, hidden below 120 or with the arrow tab, a double-click back to 232, and arrow keys, Home, End and Enter on the seam. Width and state are read before Home is shown, so its first frame is right. The page sits in the grid's last column, so it does not move when the panel leaves. The keys are `formpdf.homeNav` and `formpdf.homeNavHidden`, written when a drag ends and never during it.

## 167. The dock's tour once, and the window's settings on any port · _v0.74.0 (app.ts tourSeen, keepTour, tourAgain, firstRun; dock-adapter.ts setDockTourSeen; ../../src-tauri/src/window_store.rs; ../../backend/app/routers/system.py set_settings agentTourSeen)

The engine takes a new port at each start, and a web view keeps `localStorage` for each port, so the dock's "seen" mark was lost and the tour came back every time; so were the theme and the panel sizes. The mark is now `agentTourSeen` in the engine's settings, set when the tour starts, and the tour waits until the settings have been read. For the rest the shell keeps the window's storage in `window-store.json` in the app's config folder and puts it back before any page script runs (`window_store.rs`, FormPath's file). Nothing secret is in that storage: the window key is not kept there and provider keys never reach the page. "Show agent dock tour again" is in Preferences, Plugins, Outside Agents, and in the command search.

## 168. All 26 family themes · _v0.74.0 (ui/themes.ts THEMES; ../index.html PROFILES)

Graphite, Dusk, Fjord, Aurora and Cocoa come from FormDeck's table, in the bundle and in the head script, so neither flashes. The eight themes the picker held back (Ember, Violet Haze, Slate, Mono Ink, Deep Ocean, Rose Noir, Terminal Green, High Contrast) are offered again; the README already said 26.

## 169. Preferences: a gear in the title bar, keys on the rail, a window that moves · _v0.74.0 (pdf/workbench.ts SHELL; ui/prefs-frame.ts railKeys, keepInside, movable; ui/app-dialogs.ts PreferencesDialog; styles/app-dialogs.css)

The workbench had no button for Preferences. The family's gear sits at the right end of the title bar, before Close. Up, Down, Home and End walk the rail, which is one Tab stop; Tab stays inside the window and Mod+comma closes it again. Dragging the head moves the window with its rail and wire, and the place is kept in `formpdf.dialogSpots`, held so that part of the head can always be reached. Under 900 px the rail shows icons only. `prefs-frame.ts` is the same file as FormDeck's.

## 170. Right-click never opens the browser's menu · _v0.74.1, logged 2026-12-23 (ui/browser-menu.ts new; main.ts; ../public/splash.html; ../../src-tauri/src/browser_menu.rs new, main.rs)

The window is a web page, so a right-click opened the browser's menu (Back, Refresh, Save as, Print). One listener on `document`, in the bubble phase, cancels it; the splash page has the same line in its own script. `ui/browser-menu.ts` is the family's file, unchanged.

The menu stays only where text is typed, form fields on a PDF page among them. `closest("input")` alone would also keep it on sliders, checkboxes and colour swatches, so those types are named and left out. The terminal keeps it because xterm moves its text box under the pointer, so the menu there is Cut, Copy, Paste. Text selected on a PDF page is not a text field, so it has no menu; it stays selected and is copied with the keyboard. Android is skipped: a long press there selects text and no browser menu exists.

A page an extension draws is a sandboxed frame of another origin, which the page cannot reach. In the desktop app the shell does it: `src-tauri/src/browser_menu.rs` (the family's file, unchanged) runs the same rule in every frame of the window through `initialization_script_for_all_frames`. The sandbox stays as it is. In a browser tab an extension's page keeps the browser's menu.

## 171. The Translate tab · _v0.75.0, logged 2026-12-26 (tools/translate.ts; translate/api.ts, store.ts, list.ts, locate.ts, dialogs.ts; styles/translate.css; pdf/tools.ts Tool.text, ToolHost.open; pdf/workbench.ts key, the translate set; pdf/workspace.ts Translate; automation/command-meta.ts; ui/i18n.ts translateText)

Five sections in one tab, shown by the pane's own chips: Segments, Checks, Terms, Copy and files, Models. `store.ts` holds the translation and never touches the page; `tools/translate.ts` paints what it says changed. The PDF is never changed, so nothing here goes in the workbench history.

The list. `WindowedList` keeps the rows in view and six more; row n always sits in slot n % pool, so one row of scrolling patches one node, and rows are all 54 px so any row can be reached without measuring. All segments are fetched, 500 at a time, because filter and search look at source and target together. The first 500 are shown at once. The scroller has `will-change: transform`: without its own layer a software-drawn window repainted the panel on each frame (100 ms a frame at 4x CPU, 33 ms with it, 17 to 33 idle on the same loaded machine).

Words in rows. `translateText` asked the language tables about every text before asking whether it may be translated at all. With segments going past, that ran every pattern on the person's own text; it now asks `skipped` first. The few words a row shows (Match 86%) are translated once and kept in `said`, and the row's side is `data-no-i18n`.

Where a segment is on the page. The engine says which page. `locate.ts` finds the words in that page's own text layer, with spaces, line ends, hyphens and `{1}` marks left out, going forward through the page so a sentence that is there twice is found in its own place. A page is searched once, when its text is on screen. If the engine ever sends `rects`, those are used. The page scrolls only when the mark is not already in view, so stepping down a page does not jump.

Saving. Typing saves after 600 ms, and leaving the segment saves at once. Requests go one batch at a time, in order. What failed for lack of an answer is kept and sent with the next change; what the engine refused (a locked segment) is dropped and said. Rows changed while a reload runs keep the person's version (`touched`). A confirmed segment's `also` list updates the others that say the same.

Keys are commands, and `key` runs them before the typing check, since the caret is nearly always in the translation. None uses Ctrl+Alt: that is AltGr on many keyboards, and AltGr+2 or AltGr+C type characters. Alt+Shift with F, E, V, T, W or H is left alone because the menu bar opens on Alt and a letter.

Match strength 1.01 (same text, same neighbours) shows as Match 101%.

Under a built copy stand the engine's findings beside the misfits (`api.ts said`): what is not translated, signatures left out, letters no font draws, the project's notes. "All the text fits." alone read as "all is well". They are kept in the project's `built`, so they are there after a restart. `fresh()` comes before a pretranslate, a check, an import and a copy: when the open PDF is another version than the project's, the engine reads it again and carries the translations over. The choice of no model is stored as `none`; an empty model means the engine chooses.

## 172. Citations in Edit PDF · _v0.75.0, logged 2026-12-26 (tools/cite.ts new; ui/formcite.ts new; tools/richtext.ts CiteMark, runHtml, styleOf, collect, TextEditor.insert; tools/content.ts writingAt, writeRuns, selectText, finishEdit; ui/app-dialogs.ts)

A citation in text being edited is a span the caret cannot enter (`contenteditable="false"`), so typing next to it never becomes part of it; Backspace removes it whole. A bibliography stays editable, since a person may want to correct an entry, and Update citations writes it again.

A click outside the page editor ends the edit, and the panel shows one section at a time, so the way in from an edit is a button in the Text section's own row (`fs-insert-citation`). The dialog carries `data-keeps-text`, which the content tool's listener leaves alone, so a citation can be searched for and put at the caret. When an edit that holds or held a citation is saved, `fs-cites-changed` runs Update citations without a message, because a new citation can change the numbers of the ones after it. That is a second undo step.

Preferences and Connect to FormCite use the same account block. FormCite's sentences are written in both the engine and `CITE_SAYS`, so that the page translator has them as keys. The engine's citation actions are not recorded into action lists: their items belong to one library.

## 171. Closing asks to save, and slow actions keep your changes · _v0.74.2, logged 2026-12-25 (pdf/workbench.ts holdClose, commit; pdf/panels.ts; pdf/fill.ts; ui/native-menu.ts; ../../src-tauri capabilities/default.json)

kind: fix · logged: v0.74.2 · 2026-12-25

The window closed with unsaved work. onCloseRequested now asks Save, Close without saving or Cancel; the app menu's Quit is our own item that closes the window (PredefinedMenuItem Quit removed). If the page's code fails during the check, a document that reads as unchanged still closes. There is no time limit for a hung page, Quit from the macOS Dock and logout do not ask, and Android back is not covered. A slow result made from an older version is refused and only the comments and values that were sent are cleared; flush still clears form-editor changes made during the request. Dropdowns show the file's option names and store the codes.

## 172. Dock 2.4.1, menus in a zoomed tab, reload and shutdown · _v0.74.2, logged 2026-12-25 (dock/; ui/menu.ts, dropdown.ts, ui-scale.ts; ../../src-tauri window_store.rs, win_job.rs, desktop_entry.rs, main.rs)

kind: fix · logged: v0.74.2 · 2026-12-25

The dock folder is at 2.4.1 and recovers from dropped connections and failed installs; its MANIFEST.json was edited by hand, the repo has no writer for it. Menu positions divide client coordinates by the root zoom. The window settings script keeps changes through a reload. The Windows job allows breakaway. The Linux menu entry quotes odd folder names. On unix the shell sends the engine SIGTERM and waits three seconds before the kill; it uses ps to tell that the pid is still our child, since CommandChild has no try_wait.

## 173. A close the page does not answer, drafts, Quit and a stopped engine · _v0.74.2, logged 2026-12-25 (pdf/workbench.ts, form.ts, organize.ts, annotate.ts; ui/native-menu.ts; ../../src-tauri/src/main.rs close_heard, watch_close, quit, engine_gone)

kind: fix · logged: v0.74.2 · 2026-12-25

Supersedes the limits named in entry 171. The shell waits four seconds for the page to say it heard a close, then asks natively "Close anyway" or "Wait". Quit is the native menu item app-quit, handled by the shell, so a hung page can still be quit. Unapplied work is kept about 0.7 s after each change and offered again when that PDF is opened; Quit from the macOS Dock and logout rely on it. If the engine ends while the shell did not stop it, the shell says so and closes. Prepare form clears only what was sent, so changes made during the request stay.

## 174. Right-click on selected text, right-to-left fields and dock 2.4.2 · _v0.74.2, logged 2026-12-25 (ui/browser-menu.ts; pdf/fill.ts; dock/)

kind: fix · logged: v0.74.2 · 2026-12-25

Selected text gets the system menu again. Form inputs use dir=auto. The dock folder is at 2.4.2, the same bytes as in the other apps.


