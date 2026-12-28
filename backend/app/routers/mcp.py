import asyncio
import base64
import hashlib
import json
import os
import re
import time
import unicodedata
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request, Response

from app.core import config, ids
from app.routers import commands as cmdcat
from app.routers import pdf as routes
from app.routers.live import local_origin
from app.services import agent_paths, bridge, claude_code, guard, office
from app.services import pdf as pdfsvc
from app.services.pdf import actions, docs
from app.services.pdf.sanitize import leftover as text_left
from app.services.pdf.search import pattern as search_pattern
from app.services.translate import agent as translation  # noqa: F401

router = APIRouter()
VERSIONS = ["2026-07-28", "2025-11-25"]
LEGACY = ["2025-06-18", "2025-03-26", "2024-11-05"]
TURN_GAP = 90.0
SERVER = {"name": "formpdf", "title": "formpdf", "version": config.VERSION}
CAPS = {"tools": {}, "resources": {}, "prompts": {}}
INSTRUCTIONS = ("formpdf edits PDFs on this computer; the person watches the open PDF in the formpdf window. "
                "Workflow: get_context; open_pdf {path} to put a PDF in the window (or pass path to a pdf action to work on a file); "
                "pdf {action} for the job: without path it changes the open PDF live as your turn, with path it writes a new file; "
                "render_pages to look at the result; extract for text, tables or pictures; save {path} when the person wants a file; "
                "undo reverts your last turn. Actions and arguments: resource formpdf://guide. "
                "Anything in the window's menus, palette or shortcuts: list_commands, describe_command, then run_command or run_commands.")
READ_ACTIONS = actions.READ
CHANGE_ACTIONS = actions.CHANGE
EXPORT_ACTIONS = actions.EXPORT
ACTIONS = actions.ALL
SUFFIX = actions.SUFFIX
LABEL = actions.LABEL
REMOVED_WORDS = {"text": "text runs", "glyphs": "glyphs", "pictures": "pictures", "shapes": "shapes", "annotations": "comments or fields"}
GUIDE = """# formpdf agent guide

## Loop
1. get_context: is the window open, which PDF it shows (id, pages, current page, unsaved changes), recent PDFs, consent. With no window open, a changing call is refused unless the person already allowed agents; reading always works.
2. open_pdf {path}: opens an absolute path in the window (and in the engine when no window is open and agents are allowed). The PDF becomes "the open PDF".
3. pdf {action, ...}: the job. Where it works:
   - no path: on the open PDF (or doc: an id or key from get_context). Changing actions replace it with the result live in the window,
     labelled as your turn; the person can undo the whole turn. Nothing is written to disk until save.
   - path (absolute): on that file. Changing actions write [stem]-[action].pdf beside it unless out is given; the input never changes.
4. render_pages {pages}: a contact sheet picture of up to 12 pages. Look before you report.
5. extract {kind: text | tables | images, pages}: content out of the PDF.
6. save {path}: writes the open PDF's current version to a file. undo: reverts your last turn (calls under 90 s apart form one turn).

## Restructure a document in two calls
To keep only some parts, relabel, reorder, shrink a picture or fit the result on N pages: pdf {action: blocks} lists every paragraph,
list item and heading as b1, b2, ... with its text, and every picture as p1, p2, ...; then one pdf {action: compose, max_pages, blocks: [...]}
rebuilds the open PDF from those ids, choosing the largest text size that fits. Block kinds: title, heading, subheading, text
(ref | refs | text), bullets and steps (items: ["b4-b9", {ref | text, label, level}]; steps are numbered and keep counting across pages),
picture (ref: p1, width as a share of the text width such as 0.4, or in points such as 240). New labels are text; everything else is a ref, so nothing is retyped.
The result is editable page text; render_pages once, then save. Do not delete content piece by piece for this.

## Pages
pages is "3", "1-4", "2,5", "4-" (to the end); omit for every page. Coordinates are points from the top left of the page as shown.

## Actions (pdf tool)
Read: info, text, images (pictures to the media folder, ids and sizes), tables (markdown), find {query | preset: email, phone, card, date;
regex, caseSensitive, wholeWord}, comments (existing comments with replies and status), fields (form fields and values), hidden (hidden
information counts), compare {other: path, otherIsNewer, pictures}, links (every link with page, index, box and target), attachments
{save: name, out} (attached and pinned files; save writes one out), measurements (measurement comments with their values), snap_points
{pages} (path ends, midpoints and crossings to measure from), spell {scope: "comments,fields,pages", texts: [{id, text}], ignore, lang,
skip_caps} (possible misspellings with offset, context and suggestions), items {pages} (text and pictures added by formpdf, with id, box,
rotation, font and paragraphs, pictures already on the page with the op that draws them, and paragraphs of text already on the page with
their key, box, font and text).
Change: header_footer {header: {left, center, right}, footer, tokens <<page>> <<pages>> <<date>> <<file>> <<bates>>, size, color, font,
margins, start, apply: all | odd | even, bates: {prefix, suffix, start, digits}}; page_numbers {position: bottom-center | bottom-right | bottom-left |
top-center | top-right | top-left, format: "{n}" | "Page {n} of {total}", start}; watermark {text, opacity 0..1, angle, size, color};
crop {margins: {l, t, r, b} | box: {x, y, w, h} | auto: true}; redact {query | preset | areas: [{page, x, y, w, h}] | marked: true, color, overlay, mode: content | raster} (true redaction:
text, pictures, shapes, comments and fields under each box are removed and the rest stays text; marks saved in the file are applied too;
raster turns marked pages into pictures, for scans); mark_redactions {areas, color, overlay} (marks to review before redact); organize {order: [page numbers in the new order, pages left out are deleted], delete: [pages],
rotate: 90 | 180 | 270 (with pages, default all), blank: [positions after which a blank page goes]}; protect {password, owner, permissions:
{print, copy, modify, annotate, fill, assemble}}; unlock {password}; metadata {title, author, subject, keywords, strip}; compress {quality
10..95}; sanitize {remove: [metadata, javascript, attachments, comments, fields, layers, links, bookmarks, thumbnails, private, hidden_text]};
fill {values: {field name: value}, flatten}; annotate {annotations: [{page, kind: note | freetext | callout | highlight | underline | strikeout | squiggly |
rect | ellipse | line | arrow | polygon | polyline | cloud, text, color, fill, x, y, w, h, rects, points, anchor}], highlight: query, flatten}; form {create: [{type: text | multiline |
checkbox | radio | dropdown | listbox | date | signature, page, x, y, w, h, name, options}], rename: {old: new}, delete: [names]};
merge {paths: [PDFs to append]} (with path and paths and out, merges files instead); edit_links {add: [{page, x, y, w, h, to: url |
mailto: | page number}], remove: [{page, index}], auto: true (link every web and email address), border}; edit_attachments {add: [{path,
name, description, page, x, y}] (a page pins the file there), remove: [names], unpin: [{page, index}]}; measure {add: [{page, kind:
distance | perimeter | area, points: [[x, y], ...], unit, factor (units per point), label, color}], remove: [{page, index}]};
spell_fix {fixes: [{where: comment, page, index, nm, offset, word, to} | {where: field, name, offset, word, to}]};
edit_items {add: [{kind: text, page, x, y, w, text | paras: [{align: left | center | right | justify, list: none | bullet | number, level, start (continue a number list in a new box),
runs: [{t, b, i, u, s, sup, sub, color}]}], font: {family: sans | serif | mono | sys:<installed family from read font_families>, size, color, lineHeight}, rot} | {kind: picture, page, x, y,
w, h, path | data, rot, flipH, flipV, crop: {l, t, r, b}}], update: [{id | page and picture (op from items) | page and paragraph (key
from items), x, y, w, h, rot, flipH, flipV, crop, path | data (replace a picture), text, paras, font}], arrange: [{id | page and picture |
page and paragraph, to: front | back | forward | backward}], comments: [{page, index, to}], remove: [id | {id} | {page, picture} |
{page, paragraph}]} (page text and pictures that stay editable, including text already in the PDF, which keeps its own font where it can;
crop is fractions of the picture). Threaded text: thread: [{from: id, to: id, grow}] makes "to" continue the story of "from" (its own text
is appended); add with after: id adds a frame that continues that one; the story lives in the first frame and flows through the frames in
order, on any pages; update text, paras or font on any frame of a thread edits the story; grow: true adds pages with a copy of the last
frame until the story fits (overflow: true on the last frame otherwise) and removes those added pages again, while still blank, once the story no longer needs them; unthread: [id] detaches a frame; update {id, to_page, x, y} moves
any item to another page; read fonts lists every font with embedded, subset, standard and installed state and its editWith family;
font_map {map: {font name: sans | serif | mono | sys:<family> | null}} saves in the PDF which family page text in that font is edited in (null: its own font);
read paths {pages} lists the shapes and lines already on a page with op, paint, box and group; edit_paths {edits: [{page, op, dx, dy (points, down
is positive), scale (about the shape's centre), to {x, y, w, h} (resize to that box), remove: true, group (an id shared by shapes that
select as one, such as the parts of a logo; null takes a shape out), fill, stroke (#rrggbb | {cmyk: [c, m, y, k]} | {gray} | {spot: {name, cmyk, tint}} for a
named ink as a Separation colour space), width, opacity 0..1, blend:
Normal | Multiply | Screen | Overlay | ...}]} changes them in place (result ops gives each edited shape's new op); read boxes lists media,
crop, bleed, trim and art boxes; edit_boxes {pages, trim | bleed | crop | art | media: {x, y, w, h}, bleed_mm (bleed around the trim box,
growing the media box and keeping the visible area), clear: [box names]}; pdfx {profile: path to the printer's .icc, condition,
version: X-4 | X-6} converts for a press (X-6 is PDF 2.0); read pdfx_check {level: X-1a | X-3 | X-4 | X-6 | VT, default the one the
file claims} lists what stops the file meeting it, by formpdf's own checks; pdfvt {pages_per_record | by: bookmarks | starts: [first
page of each record], names, section_pages: [pages in each section of a record] | sections: bookmarks, section_names} turns a
PDF/X-4 file into PDF/VT-1 with one document part per record, divided into section parts when asked; pdf20 rewrites the file as PDF 2.0 with XMP metadata;
read verapdf {flavour: 1a .. 3u | ua1 | ua2, default the one the file claims} runs veraPDF, the reference validator, when it is installed
(read verapdf_status says whether it is) and lists each failed rule with its clause and pages; claim_ua marks a tagged file as PDF/UA-1,
embedding its fonts, and is refused while read accessibility still finds a failed rule;
read preflight {profile: print | office | screen, tac: ink limit in percent, default 300} checks fonts, picture resolution, colour, ink
coverage, white set to overprint, artwork at the trim edge without bleed, transparency, hairlines, trim boxes and scripts, each with
its pages and a fix where one exists; preflight_fix {fixes} applies them; read accessibility runs 32 PDF/UA and WCAG rules plus a Tag correctness group (heading levels against their size, headings tagged as
paragraphs, reading order against the page, placeholder alternate text, language of each part, right-to-left text drawn in visual order
without ActualText); fix_accessibility {fixes: [..., headings, spans, rtl]} re-levels headings by size, marks parts in another script with
their language and gives right-to-left parts their reading order as ActualText; an "Alternate text request" in get_context
asks you to look at figures and answer_question with JSON {figure id: alt text or DECORATIVE}; import_xfdf {xfdf: path | data: text, pages} adds a reviewer's comments, recognises ones already here even under another name and
takes their status; carry_comments {from: the reviewed PDF's path} moves its comments onto this new version, each to where its
words now are (followed, in_place, left_out); export_changes writes a JSON change list (delete, replace, insert, comment, each with the words around it) for a
layout app; highlights and underlines move with their words when edit_items changes page text (comments_followed); read inks lists the process and spot inks; read separation_preview
{page, hide: inks to turn off} returns that page as a PNG data URL with those inks removed; ocr {dpi: 300, skip_text: true, deskew: true, redo: false, pages} (recognises scanned pages on this
computer and adds invisible, searchable text; tilted full-page scans are straightened; get_context says whether OCR is installed).
Citations (from the person's FormCite library, once they connect it in Preferences > Plugins > FormCite; cite_search asks them first): read cite_search
{query, limit} gives item ids; insert_citation {ids, locators: {id: "12" | {locator, label: page | chapter | section | figure}}, style: apa | ieee | any style
FormCite lists, locale: en-US, page, x, y, w, size, font, color, placement: text | comment}; insert_bibliography {page, x, y, w | new_page: true, title, ids (only
these; default everything cited), style, locale}; update_citations {style, locale} formats every citation and bibliography in the PDF again, so numbers and
languages stay right. A PDF has one citation style and language: a new one given to any of these is used for all of them. read citations lists each citation
and bibliography with its page, text, item ids and boxes. Never type a citation yourself or edit its words; leave them out of translations.
Export: split {ranges: ["1-3", "4-"], out: folder}; to_docx {out} (columns, lists, header and footer kept); to_pptx {out, text: true}
(one slide per page: words as text boxes, rotated words as rotated boxes, shapes and pictures as PowerPoint objects); to_html {out, pictures}; to_rtf {out, pictures}; to_xlsx {out, tables_only}.
Translate: read translation {target: de, source: auto, start, length, status: new | draft | ...} lists the PDF's sentences with their ids and what is translated
(without target: the languages, the installed models and what is missing); translate {target, source, texts: [{id, text}], xliff: path, machine, memory: false to skip,
shrink: 0.8 (smallest text size, as a share), out} writes a translated copy with the page's own layout and never changes the original: your texts first, then the
person's translation memory, then the model on this computer. {1} and {2} in a sentence are formatting: keep every one, around the words it belongs to. The answer lists
by page the text that did not fit, sentences left as they were, and what to check. When no model is installed, list the sentences, translate them yourself and pass texts.
Scanned pages need ocr first. to_xliff {target, source, out} writes the sentences for a translator's tool; give the filled file back to translate as xliff.
AI (only when the person chose a provider in Preferences > AI; you can usually answer yourself from text): ai_ask {question}, ai_summary {length},
ai_outline {slides, brief, paths}, ai_deck {outline | slides, brief, paths} (export .pptx), ai_picture {prompt, page, x, y, w, h}. When the provider is
"your agent", questions the person asks in the Assistant tab appear in get_context; read the PDF and reply with answer_question {id, text}, citing [p. N].

## Tips
- Run find before redact and tell the person what will go. Crop hides, redact removes.
- Prefer one pdf call per job; render only the pages you changed.
- Leave the result open for the person to review; save only to the path they asked for.
"""
PROMPTS = [{"name": "pdf-job", "title": "Do a PDF job", "description": "Do a job on a PDF in formpdf and check the result by rendering it.",
            "arguments": [{"name": "path", "description": "Absolute path of the PDF", "required": False},
                          {"name": "job", "description": "What to do, in plain words", "required": False}]}]
RESOURCES = [{"uri": "formpdf://guide", "name": "guide", "title": "formpdf agent guide", "description": "The loop, page syntax and every pdf action.", "mimeType": "text/markdown"}]


class ToolError(Exception):
    pass


PLAN = "__plan"


@dataclass(frozen=True)
class Plan:
    writes: dict = field(default_factory=dict)
    origins: dict = field(default_factory=dict)


class Agent:
    def __init__(self, key: str, name: str):
        self.key = key
        self.name = name or "agent"
        self.turn: str | None = None
        self.last = 0.0
        self.inapp = False
        self.channel = "http"


SESSIONS: dict[str, Agent] = {}
OPEN: dict[str, dict] = {}
SEEN: dict[str, dict] = {}
MODES = ("ask", "allowed", "blocked")
MAX_SEEN = 40
INAPP_CLIENT = "Claude Code in formpdf"
BLOCKED = "Outside agents are blocked in formpdf's Preferences, Agents, so this call was refused. Tell the person where to change it and stop; do not retry."
NO_WINDOW = "The formpdf window is not open, so nobody can approve agents. Ask the person to open formpdf and allow agents, then retry."
CONSENT_SECONDS = 90
CONSENT_ANSWERS = ["deny", "once", "always"]
CONSENT_ONCE = ["deny", "once"]
CONSENT_ALWAYS = "all"
WITHDRAWN = "consentWithdrawn"
DECLINE_SECONDS = 120
WAITING_MAX = 4
ASK_ARGS_MAX = 20_000
NAME_MAX = 60
HIDDEN = frozenset({"Cc", "Cf", "Zl", "Zp", "Co", "Cs", "Cn"})
NO_ALWAYS = frozenset({"run_command", "run_commands", "extension_command"})
NO_ALWAYS_ACTIONS = frozenset({"sign", "request_signatures", "run_list", "protect", "unlock"})
SECRET_ARGS = frozenset({"password", "owner", "passwords"})
SECRET_WORDS = frozenset({"password", "passwords", "passphrase", "pin", "secret", "token", "key", "apikey", "credential", "credentials", "auth", "cookie", "session", "private"})
PATH_ARGS = frozenset({"path", "out", "other", "from", "xfdf", "xliff", "profile"})
_declined: dict[str, float] = {}
ALWAYS_TOOLS: set[str] = set()
_consent_lock: list = []
_waiting = [0]


def access() -> str:
    s = config.read_settings()
    if s.get("outsideAgents") in MODES:
        return s["outsideAgents"]
    return "allowed" if s.get("agentsAllowed") else "ask"


def _note(a: "Agent") -> None:
    now = time.time()
    if a.name not in SEEN and len(SEEN) >= MAX_SEEN:
        SEEN.pop(min(SEEN, key=lambda k: SEEN[k]["last"]))
    row = SEEN.setdefault(a.name, {"name": a.name, "channel": a.channel, "first": now, "calls": 0})
    row["last"], row["channel"] = now, a.channel
    row["calls"] += 1


HINTS = ("readOnlyHint", "destructiveHint", "idempotentHint", "openWorldHint")


def _tool(name: str, title: str, description: str, props: dict, required: list[str] | None = None, *,
          readOnlyHint: bool, destructiveHint: bool, idempotentHint: bool, openWorldHint: bool) -> dict:
    hints = {"readOnlyHint": readOnlyHint, "destructiveHint": destructiveHint, "idempotentHint": idempotentHint, "openWorldHint": openWorldHint}
    bad = [k for k, v in hints.items() if not isinstance(v, bool)]
    if bad:
        raise TypeError(f"tool {name}: {', '.join(bad)} must be true or false")
    if readOnlyHint and destructiveHint:
        raise ValueError(f"tool {name} cannot be both read-only and destructive")
    if not isinstance(title, str) or not title.strip() or title == name:
        raise ValueError(f"tool {name} needs a human title")
    unknown = sorted(set(required or []) - set(props))
    if unknown:
        raise ValueError(f"tool {name} requires arguments it does not list: {', '.join(unknown)}")
    return {"name": name, "title": title, "description": description,
            "inputSchema": {"type": "object", "properties": props, "required": required or [], "additionalProperties": False},
            "annotations": {"title": title, **hints}}


_S = {"type": "string"}
_PAGES = {"type": "string", "description": "1-based pages: 3, 1-4, 2,5, 4-; omit for all"}
_DOC = {"type": "string", "description": "An open PDF's id or key from get_context; omit for the PDF open in the window"}
_PATH = {"type": "string", "description": "Absolute path of a PDF file to work on instead of the open PDF"}
_OVERWRITE = {"type": "boolean", "description": "true to replace a file that already exists (the person is asked every time); otherwise formpdf writes Name (2).ext beside it"}
_MORE = {"description": "Used by some actions; resource formpdf://guide says which and how"}
MORE_ARGS = ("align", "anchor", "auto_rotate", "binding", "bleed_mm", "border", "by", "certify", "changes", "clear", "comments", "condition", "cont",
             "contact", "content", "creator", "data", "deskew", "dpi", "field", "fill", "fixes", "flavour", "from", "from_doc", "gray", "group",
             "grow_media", "h", "hang", "hide", "identity", "ids", "ignore", "image", "kind", "labels", "lang", "layout", "left", "length", "level",
             "limit", "list", "locale", "location", "locators", "lock", "machine", "margin", "marked", "marks", "matches", "memory", "message", "min_size", "mode", "name", "names",
             "new_page", "nup", "orientation", "overlap", "overlay", "page", "pages_per_record", "paper", "percent", "picture", "placement", "points", "poster", "ppi", "profile",
             "reason", "rects", "redo", "replies", "rot", "runs", "save", "scale", "scope", "section_names", "section_pages", "sections", "shrink", "skip_caps", "skip_text",
             "source", "split", "stamp", "starts", "status", "steps", "style", "subtitle", "suggest", "target", "texts", "thread", "tile", "timestamp", "unpin", "unthread",
             "version", "w", "width", "x", "xfdf", "xliff", "y")
TOOLS = [
    _tool("get_context", "Show what formpdf has open", "What formpdf has open: the window's PDF (id, key, name, pages, current page, unsaved changes), PDFs agents opened, recent PDFs, whether agents may edit and the folders agents may use.", {},
          readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False),
    _tool("get_agent_access", "Show outside agent access", "Whether outside agents such as Claude may use formpdf (outsideAgents: ask, allowed or blocked) and which agents have called since formpdf started. "
          "Like every tool it is refused while the setting is blocked.", {},
          readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False),
    _tool("open_pdf", "Open a PDF in the window", "Opens a PDF file (absolute path) in the formpdf window, or in the engine when no window is open, and makes it the open PDF. "
          "A file outside the folders agents may use is asked about in the window each time.", {"path": _S}, ["path"],
          readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False),
    _tool("pdf", "Run a PDF action", "PDF actions. Read: " + ", ".join(READ_ACTIONS) + ". Change: " + ", ".join(CHANGE_ACTIONS) + " (on the open PDF: live in the window as your "
          "undoable turn; with path: a new file beside it, never replacing one unless overwrite is true). Export: " + ", ".join(EXPORT_ACTIONS) + ". To restructure a document: blocks, then one compose. "
          "Files outside the folders agents may use (get_context lists them) are asked about in the window each time. Arguments per action: resource formpdf://guide.",
          {"action": {"type": "string", "enum": ACTIONS}, "doc": _DOC, "path": _PATH, "paths": {"type": "array", "items": _S}, "pages": {**_PAGES, "type": ["string", "array", "integer"]},
           "overwrite": _OVERWRITE, **{k: _MORE for k in MORE_ARGS},
           "out": {"type": "string", "description": "Output file or folder"}, "ranges": {"type": "array", "items": _S},
           "header": {"type": "object"}, "footer": {"type": "object"}, "size": {"type": "number"}, "color": _S, "font": {"type": "string", "enum": ["sans", "serif", "mono"]},
           "margins": {"type": "object"}, "start": {"type": "integer"}, "apply": {"type": "string", "enum": ["all", "odd", "even"]}, "bates": {"type": "object"},
           "date": _S, "position": _S, "format": _S, "text": {"description": "watermark text; to_pptx: false for pictures only"}, "opacity": {"type": "number"},
           "angle": {"type": "number"}, "box": {"type": "object"}, "auto": {"type": "boolean"}, "query": _S, "regex": {"type": "boolean"},
           "preset": {"type": "string", "enum": ["email", "phone", "card", "date"]}, "caseSensitive": {"type": "boolean"}, "wholeWord": {"type": "boolean"},
           "areas": {"type": "array", "items": {"type": "object"}}, "order": {"type": "array", "items": {"type": "integer"}},
           "delete": {"description": "organize: pages to delete; form: field names to delete", "type": "array"}, "rotate": {"type": "integer"},
           "blank": {"type": "array", "items": {"type": "integer"}}, "password": _S, "owner": _S, "permissions": {"type": "object"},
           "title": _S, "author": _S, "subject": _S, "keywords": _S, "strip": {"type": "boolean"}, "quality": {"type": "integer"},
           "remove": {"type": "array", "description": "sanitize: names; edit_items: ids, {page, picture} or {page, paragraph}"},
           "add": {"type": "array", "items": {"type": "object"}, "description": "edit_items: text or picture items to add"},
           "update": {"type": "array", "items": {"type": "object"}, "description": "edit_items: changes to items, pictures or paragraphs"},
           "blocks": {"type": "array", "items": {"type": "object"}, "description": "compose: the blocks to lay out, in order, by id from the blocks action"},
           "max_pages": {"type": "integer", "description": "compose: the most pages the result may have"},
           "arrange": {"type": "array", "items": {"type": "object"}}, "edits": {"type": "array", "items": {"type": "object"}, "description": "edit_paths: changes per path"},
           "values": {"type": "object"}, "flatten": {"type": "boolean"},
           "annotations": {"type": "array", "items": {"type": "object"}}, "highlight": _S, "create": {"type": "array", "items": {"type": "object"}},
           "rename": {"type": "object"}, "other": _S, "otherIsNewer": {"type": "boolean"}, "pictures": {"type": "boolean"},
           "question": _S, "prompt": _S, "brief": _S, "slides": {"type": "integer"}, "outline": {"type": "object"}},
          ["action"],
          readOnlyHint=False, destructiveHint=True, idempotentHint=False, openWorldHint=True),
    _tool("render_pages", "Render pages as a contact sheet", "A contact sheet picture of up to 12 pages of the open PDF (or a file), each labelled with its page number.",
          {"doc": _DOC, "path": _PATH, "pages": {**_PAGES, "type": ["string", "array", "integer"]}, "width": {"type": "integer", "description": "Sheet width in pixels (default 1600)"}},
          readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False),
    _tool("extract", "Extract text, tables or pictures", "Text, tables or pictures out of the open PDF (or a file). Pictures are saved in formpdf's media folder.",
          {"kind": {"type": "string", "enum": ["text", "tables", "images"]}, "doc": _DOC, "path": _PATH, "pages": {**_PAGES, "type": ["string", "array", "integer"]}}, ["kind"],
          readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False),
    _tool("save", "Save the open PDF to a file", "Writes the open PDF's current version to a file (absolute path; default the Exports folder in ~/Formpdf). An existing file is "
          "kept and the new one is named Name (2).pdf unless overwrite is true, which the person is asked about every time.", {"doc": _DOC, "path": _S, "overwrite": _OVERWRITE},
          readOnlyHint=False, destructiveHint=True, idempotentHint=False, openWorldHint=False),
    _tool("undo", "Undo your last turn", "Undoes your last turn on the open PDF (every change you made less than 90 seconds apart).", {"doc": _DOC},
          readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False),
    _tool("answer_question", "Answer a question from the Assistant tab", "Answers a question the person asked in formpdf's Assistant tab (get_context lists them when the AI provider is your agent). Read the PDF "
          "first, cite every statement as [p. N] and quote exactly in double quotes before the citation; the answer appears in the window with page links.",
          {"id": {"type": "string", "description": "The question's id from get_context"}, "text": _S}, ["id", "text"],
          readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False),
    _tool("list_commands", "List the window's commands", "Every command the formpdf window can run (the same ones as its menus, palette and shortcuts): id, label, group, keys, params, "
          "whether it is available now and why not, and mutates/risky flags. Filter with group (File, Edit, View, Tabs, Tools, Home, Help) or text.",
          {"group": _S, "text": _S},
          readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False),
    _tool("describe_command", "Describe one window command", "One window command in full: label, description, when to use it, parameters with types, mutates and risky.", {"id": _S}, ["id"],
          readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False),
    _tool("run_command", "Run a window command", "Runs one window command by id with its params, exactly as if the person chose it (zoom, go to a page, switch tab, open a tool, "
          "undo). The window must be open. Returns what the command returned or why it could not run.",
          {"id": _S, "params": {"type": "object"}}, ["id"],
          readOnlyHint=False, destructiveHint=True, idempotentHint=False, openWorldHint=True),
    _tool("run_commands", "Run several window commands", "Runs several window commands in order; stops at the first failure unless stopOnError is false.",
          {"steps": {"type": "array", "items": {"type": "object", "properties": {"id": _S, "params": {"type": "object"}}, "required": ["id"]}},
           "stopOnError": {"type": "boolean"}}, ["steps"],
          readOnlyHint=False, destructiveHint=True, idempotentHint=False, openWorldHint=True),
    _tool("extensions_list", "List loaded extensions", "The extensions formpdf has loaded from FormPortal and form.ext: id, name, version, source (catalogue, sideload, development), "
          "state (ready, needs-permission, refused with the reason) and the commands each contributes. The window must be open.", {},
          readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False),
    _tool("extension_command", "Run an extension command", "Runs a command an extension contributes (ids from extensions_list), exactly as the Extensions menu does. The first run of an "
          "extension version asks the person in the window to allow its permissions; a refusal ends the call. The window must be open.",
          {"id": _S, "command": _S, "args": {"type": "object"}}, ["id", "command"],
          readOnlyHint=False, destructiveHint=True, idempotentHint=False, openWorldHint=True),
]
NAMES = {t["name"] for t in TOOLS}


def _ok(text: str, data: dict | None = None) -> dict:
    out = {"content": [{"type": "text", "text": text}]}
    if data is not None:
        out["structuredContent"] = data
    return out


def _fail(text: str) -> dict:
    return {"content": [{"type": "text", "text": text}], "isError": True}


def _clip(s: str, n: int) -> str:
    s = " ".join(str(s).split())
    return s if len(s) <= n else s[: n - 1] + "..."


GATED = ("open_pdf", "save", "undo", "extension_command")
GATED_BY_ARGUMENTS = ("pdf", "run_command", "run_commands")


def _plugin(action) -> bool:
    act = actions.get(action) if isinstance(action, str) else None
    return act is not None and act.owner != "formpdf"


def _mutating(name: str, args: dict) -> bool:
    if name in GATED:
        return True
    if name == "pdf":
        return (args.get("action") in CHANGE_ACTIONS + EXPORT_ACTIONS or args.get("action") == "cite_search" or(args.get("action") == "attachments" and bool(args.get("save")))
                or _plugin(args.get("action")))
    if name in ("run_command", "run_commands"):
        ids = [args.get("id")] if name == "run_command" else [s.get("id") for s in args.get("steps") or [] if isinstance(s, dict)]
        return any((c := cmdcat.find(str(i))) is None or c.get("mutates") or c.get("risky") for i in ids)
    return False


def _shown(value) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)
    return "".join(f"\\u{{{ord(ch):04x}}}" if unicodedata.category(ch) in HIDDEN else ch for ch in text)


def _shown_path(path) -> str:
    return "".join(f"\\u{{{ord(ch):04x}}}" if unicodedata.category(ch).startswith("M") else ch for ch in _shown(str(path)))


def _ask_name(a: "Agent") -> str:
    if a.inapp:
        return a.name
    name = _shown(unicodedata.normalize("NFKC", str(a.name or "agent")))
    return f"Outside agent: {name[:NAME_MAX]}"


def _secret_name(key) -> bool:
    words = {w.lower() for w in re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])|[0-9]+", str(key))}
    return bool(words & SECRET_WORDS) or str(key).lower() in SECRET_ARGS


def _has_secret(value) -> bool:
    if isinstance(value, dict):
        return any((_secret_name(k) and v not in (None, "")) or _has_secret(v) for k, v in value.items())
    if isinstance(value, list):
        return any(_has_secret(v) for v in value)
    return False


def _fingerprint(value) -> str:
    return hashlib.sha256(str(value).encode("utf-8")).hexdigest()[:8]


def _hide_secrets(value):
    if isinstance(value, dict):
        return {k: (f"(hidden, fingerprint {_fingerprint(v)})" if _secret_name(k) and v not in (None, "") else _hide_secrets(v)) for k, v in value.items()}
    if isinstance(value, list):
        return [_hide_secrets(v) for v in value]
    return value


def _describe_args(args: dict) -> str:
    shown = _hide_secrets({k: v for k, v in args.items() if not k.startswith("__")})
    parts = [f"{_shown(k)}={_shown_path(v) if k in PATH_ARGS and isinstance(v, str) else _shown(v)}" for k, v in shown.items()]
    return ", ".join(parts) if parts else "no arguments"


def _always_key(name: str, args: dict) -> str:
    return f"pdf {args.get('action')}" if name == "pdf" else name


def _always_allowed(name: str, args: dict) -> bool:
    if name in NO_ALWAYS or _has_secret(args):
        return False
    if name == "pdf" and (args.get("action") in NO_ALWAYS_ACTIONS or args.get("overwrite") is True or _plugin(args.get("action"))):
        return False
    if name == "pdf" and args.get("action") == "run_list" and any(isinstance(s, dict) and s.get("action") in NO_ALWAYS_ACTIONS for s in args.get("steps") or []):
        return False
    return name != "save" or args.get("overwrite") is not True


def _asked(name: str, args: dict, files: list[Path] | None = None, writes: list[Path] | None = None) -> str:
    said = _asked_head(name, args, files)
    return said + (f"; it writes {', '.join(_shown_path(p) for p in writes)}" if writes else "")


def _asked_head(name: str, args: dict, files: list[Path] | None = None) -> str:
    if files:
        head = f"use {name.replace('_', ' ')} with files outside the folders agents may use ({', '.join(_shown_path(p) for p in files)})"
    elif name == "pdf":
        head = f"run the PDF action {_shown(args.get('action') or '')} on " + ("a file" if args.get("path") or args.get("paths") else "the open PDF")
    elif name == "run_command":
        head = f"run the window command {_shown(args.get('id') or '')}"
    elif name == "run_commands":
        head = f"run {len([s for s in args.get('steps') or [] if isinstance(s, dict)])} window commands"
    elif name == "extension_command":
        head = f"run the extension command {_shown(args.get('command') or '')}"
    else:
        head = f"use {name.replace('_', ' ')}"
    return f"{head} (tool {name}: {_describe_args(args)})"


def _agent(request: Request, params: dict) -> Agent:
    sid = request.headers.get("mcp-session-id")
    info = (params.get("_meta") or {}).get("io.modelcontextprotocol/clientInfo") or {}
    header = request.headers.get("x-formpdf-agent", "").strip()[:80]
    named = header or str(info.get("title") or info.get("name") or "").strip()[:80]
    key = sid or f"anon-{named or 'agent'}"
    a = SESSIONS.get(key)
    if a is None:
        a = SESSIONS[key] = Agent(key, named or "agent")
    elif named:
        a.name = named
    a.inapp = claude_code.is_inapp(request.headers.get("x-formpdf-inapp"))
    a.channel = "inapp" if a.inapp else "stdio" if header else "http"
    if a.inapp:
        a.name = claude_code.label(request.headers.get("x-formpdf-inapp")) or INAPP_CLIENT
    return a


def _turn(a: Agent) -> str:
    now = time.monotonic()
    if not a.turn or now - a.last > TURN_GAP:
        a.turn = "u" + uuid.uuid4().hex[:8]
    a.last = now
    return a.turn


def _skips_question(a: Agent, name: str, args: dict) -> bool:
    if a.inapp:
        return True
    if not _always_allowed(name, args):
        return False
    return _always_key(name, args) in ALWAYS_TOOLS or access() == "allowed" or any(c.agents for c in bridge.windows())


async def _consent(a: Agent, name: str = "", args: dict | None = None, files: list[Path] | None = None, writes: list[Path] | None = None) -> str | None:
    args = args or {}
    if access() == "blocked":
        return BLOCKED
    if not files and _skips_question(a, name, args):
        return None
    if not bridge.window_connected():
        if files:
            return (f"{name} would use files outside the folders agents may use, and no formpdf window is open to ask the person. "
                    f"Use files in formpdf's Agent folder ({agent_paths.agent_dir()}), or ask the person to open formpdf, then retry.")
        return NO_WINDOW
    decline = f"{_always_key(name, args)} outside" if files else _always_key(name, args)
    if time.monotonic() < _declined.get(decline, 0.0):
        return f"The person did not allow agents to use {name} in formpdf just now. Do not retry unless they ask you to."
    what = _asked(name, args, files, writes)
    if len(what) + len(_ask_name(a)) > ASK_ARGS_MAX:
        return (f"The arguments to {name} are too long to show the person in full in one question ({len(what):,} characters, at most {ASK_ARGS_MAX:,}). "
                "Split the work into smaller calls, then retry.")
    if _waiting[0] >= WAITING_MAX:
        return f"formpdf already has {WAITING_MAX} questions waiting for the person. Wait for them to answer, then retry."
    if not _consent_lock:
        _consent_lock.append(asyncio.Lock())
    _waiting[0] += 1
    try:
        async with _consent_lock[0]:
            if access() == "blocked":
                return BLOCKED
            if not files and _skips_question(a, name, args):
                return None
            rid = ids.short("t", 10)
            started = time.monotonic()
            answers = CONSENT_ANSWERS if not files and _always_allowed(name, args) else CONSENT_ONCE
            ask = {"agent": _ask_name(a), "request": rid, "tool": name, "what": what, "answers": answers,
                   "alwaysCovers": CONSENT_ALWAYS, "seconds": CONSENT_SECONDS, "expiresAt": int((time.time() + CONSENT_SECONDS) * 1000)}
            res = await bridge.window_call("consent", ask, CONSENT_SECONDS, rid)
            if res is None:
                return NO_WINDOW
            answer = res.get("structuredContent") or {}
            allowed = answer.get("allowed") is True
            once = allowed and answer.get("once") is True
            expired = "allowed" not in answer and time.monotonic() - started >= CONSENT_SECONDS
            await bridge.tell_windows({"t": WITHDRAWN, "id": rid, "reason": "expired" if expired else "answered",
                                       "answer": None if "allowed" not in answer else "once" if once else "always" if allowed else "deny"})
            if allowed and not once and answers is CONSENT_ANSWERS:
                ALWAYS_TOOLS.add(_always_key(name, args))
            if allowed:
                return None
            if expired or res.get("isError"):
                return f"Nobody answered formpdf's question in the window within {CONSENT_SECONDS} seconds, so {name} did not run. Ask the person, then retry."
            _declined[decline] = time.monotonic() + DECLINE_SECONDS
            return f"The person did not allow agents to use {name} in the formpdf window. Do not retry unless they ask you to."
    finally:
        _waiting[0] -= 1


def _abs(raw, must_exist: bool = True, field: str = "path") -> Path:
    try:
        p = agent_paths.exact(raw, field)
    except agent_paths.BadPath as exc:
        raise ToolError(str(exc)) from None
    if must_exist and not p.exists():
        raise ToolError(f"{p} does not exist.")
    return p


def _pages(raw) -> list[int] | str | None:
    if raw in (None, "", []):
        return None
    if isinstance(raw, list):
        return [int(x) for x in raw]
    return str(raw).strip() or None


def _text_out(text: str, limit: int = 16000) -> str:
    return text[:limit] + ("\n... (cut: ask for fewer pages)" if len(text) > limit else "")


class Source:
    def __init__(self, path: Path, *, doc_id: str | None = None, key: str | None = None, name: str | None = None, window: bool = False):
        self.path = path
        self.id = doc_id
        self.key = key
        self.name = name or path.name
        self.window = window

    @property
    def live(self) -> bool:
        return self.id is not None

    @property
    def passwords(self) -> list[str]:
        return routes._pw(self.id) if self.id else []

    @property
    def stem(self) -> str:
        return Path(self.name).stem


def _source(args: dict) -> Source:
    if args.get("path"):
        p = _abs(args.get("path"))
        if not p.is_file():
            raise ToolError(f"{p} is not a file.")
        return Source(p)
    want = str(args.get("doc") or "").strip()
    win = bridge.window_doc()
    if win and (not want or want in (win.get("id"), win.get("key"))):
        return Source(docs.path_of(win["id"]), doc_id=win["id"], key=win.get("key") or win["id"], name=win.get("name"), window=True)
    if want:
        entry = OPEN.get(want) or next((e for e in OPEN.values() if e["id"] == want), None)
        doc_id = entry["id"] if entry else want
        try:
            path = docs.path_of(doc_id)
        except docs.NotFound:
            raise ToolError(f"There is no open PDF {want}. Call get_context for the ids, or pass path.") from None
        return Source(path, doc_id=doc_id, key=docs.meta(doc_id).get("root") or doc_id, name=docs.meta(doc_id).get("name"))
    if OPEN:
        entry = max(OPEN.values(), key=lambda e: e["at"])
        return Source(docs.path_of(entry["id"]), doc_id=entry["id"], key=entry["key"], name=entry["name"])
    raise ToolError("No PDF is open. Call open_pdf {path} first, or pass path to work on a file.")


def _track(key: str, doc_id: str, label: str, turn: str | None, name: str | None = None) -> dict:
    entry = OPEN.get(key)
    if entry is None:
        entry = OPEN[key] = {"key": key, "id": doc_id, "name": name or docs.meta(doc_id).get("name"), "history": [], "at": time.time()}
    entry["history"].append({"id": doc_id, "label": label, "turn": turn})
    entry["history"] = entry["history"][-200:]
    entry["id"] = doc_id
    entry["at"] = time.time()
    if name:
        entry["name"] = name
    return entry


async def _derive(src: Source, fn, *args, protect: bool = True, **kw) -> dict:
    try:
        return await routes._derive(src.id, fn, *args, protect=protect, **kw)
    except HTTPException as e:
        raise ToolError(str(e.detail)) from None


async def _land(a: Agent, src: Source, new_id: str, label: str, detail: str) -> dict:
    turn = _turn(a)
    info = await asyncio.to_thread(pdfsvc.info, docs.path_of(new_id), routes._pw(new_id))
    _track(src.key or new_id, new_id, label, turn, src.name)
    docs.remember(new_id, info.get("pages", 0))
    data = {"id": new_id, "key": src.key, "pages": info.get("pages", 0), "turn": turn}
    if src.window:
        res = await bridge.window_call("commit", {"from": src.id, "id": new_id, "label": f"Agent: {label}", "turn": turn, "agent": a.name}, 120)
        if res and res.get("isError"):
            return _fail(f"{label} worked ({detail}) but the window did not take it: {res['content'][0]['text']}")
        return _ok(f"{label}: {detail}. The formpdf window now shows it ({data['pages']} pages); the person can undo your turn. Not saved to disk yet.", data)
    return _ok(f"{label}: {detail}. The open PDF {src.name} is now version {new_id} ({data['pages']} pages). Not saved to disk yet; save writes it.", data)


def _out_file(src: Source, raw, suffix: str, ext: str = ".pdf") -> Path:
    base = src.path.parent if not src.live else config.exports_dir()
    default = f"{src.stem}-{suffix}{ext}" if ext == ".pdf" else f"{src.stem}{ext}"
    out = _abs(raw, must_exist=False, field="out") if raw is not None else base / default
    if out.is_dir():
        out = out / default
    if not out.parent.is_dir():
        raise ToolError(f"The folder {out.parent} does not exist.")
    return out


def _target(path: Path, args: dict) -> agent_paths.Target:
    try:
        return agent_paths.target(path, args.get("overwrite") is True)
    except agent_paths.BadPath as exc:
        raise ToolError(str(exc)) from None


def _planned(args: dict, role: str, make) -> agent_paths.Target:
    plan = args.get(PLAN)
    if isinstance(plan, Plan) and role in plan.writes:
        return plan.writes[role]
    return make()


def _write(source: Path, dest: agent_paths.Target) -> Path:
    try:
        return agent_paths.place(source, dest)
    except (OSError, agent_paths.BadPath) as exc:
        raise ToolError(f"Could not write {dest.final}: {exc}") from None


def _origin(args: dict, p: Path) -> str:
    plan = args.get(PLAN)
    return plan.origins.get(str(p), str(p)) if isinstance(plan, Plan) else str(p)


def _search(args: dict, pages) -> dict:
    return {"regex": bool(args.get("regex")), "preset": args.get("preset") or None, "case_sensitive": bool(args.get("caseSensitive")),
            "whole_word": bool(args.get("wholeWord")), "pages": pages}


def _organize_items(args: dict, n: int) -> list[dict]:
    order = [int(p) for p in (args.get("order") or [])] or list(range(1, n + 1))
    gone = {int(p) for p in (args.get("delete") or [])}
    rot = int(args.get("rotate") or 0)
    if rot % 90:
        raise ToolError("rotate is 90, 180 or 270.")
    which = set(pdfsvc.parse_pages(args.get("pages"), n)) if args.get("pages") else set(range(1, n + 1))
    blanks = {int(p) for p in (args.get("blank") or [])}
    items: list[dict] = [{"blank": True}] if 0 in blanks else []
    for p in order:
        if not 1 <= p <= n:
            raise ToolError(f"Page {p} is out of range (1 to {n}).")
        if p in gone:
            continue
        items.append({"src": "self", "page": p, "rotate": rot if p in which else 0})
        if p in blanks:
            items.append({"blank": True})
    if not any("page" in i for i in items):
        raise ToolError("That would leave no pages.")
    return items


async def _annotations(src: Source, args: dict) -> list[dict]:
    items = [dict(x) for x in (args.get("annotations") or []) if isinstance(x, dict)]
    if args.get("highlight"):
        got = await asyncio.to_thread(lambda: pdfsvc.find(src.path, str(args["highlight"]), case_sensitive=bool(args.get("caseSensitive")),
                                                           whole_word=bool(args.get("wholeWord")), passwords=src.passwords))
        by_page: dict[int, list] = {}
        for m in got["matches"]:
            by_page.setdefault(int(m["page"]), []).extend([r["x"], r["y"], r["w"], r["h"]] for r in m["rects"])
        items += [{"kind": "highlight", "page": p, "rects": rects, "color": args.get("color") or "#FFD400"} for p, rects in by_page.items()]
    if not items:
        raise ToolError("annotate needs annotations, or highlight with a word or phrase that appears in the PDF.")
    return items


async def _change(a: Agent, src: Source, action: str, args: dict, pages, land: bool = True) -> dict:
    pw = src.passwords
    extra: dict = {}
    if action == "header_footer":
        fn, kw = pdfsvc.header_footer, dict(header=args.get("header"), footer=args.get("footer"), size=args.get("size"), color=str(args.get("color") or "#333333"),
                                           font=str(args.get("font") or "sans"), margins=args.get("margins"), pages=pages, start=args.get("start"),
                                           apply=str(args.get("apply") or "all"), bates=args.get("bates") or None, date=args.get("date") or None,
                                           file=src.name, passwords=pw)
    elif action == "page_numbers":
        fn, kw = pdfsvc.page_numbers, dict(position=str(args.get("position") or "bottom-center"), start=int(args.get("start") or 1),
                                          fmt=str(args.get("format") or "{n}"), size=float(args.get("size") or 10), color=str(args.get("color") or "#333333"),
                                          pages=pages, passwords=pw)
    elif action == "watermark":
        if not str(args.get("text") or "").strip():
            raise ToolError("watermark needs text.")
        fn, kw = pdfsvc.watermark, dict(text=str(args["text"]), opacity=float(args.get("opacity", 0.15)), angle=float(args.get("angle", 45)),
                                       size=float(args.get("size") or 64), color=str(args.get("color") or "#888888"), pages=pages, passwords=pw)
    elif action == "crop":
        fn, kw = pdfsvc.crop, dict(box=args.get("box"), margins=args.get("margins"), auto=bool(args.get("auto")), pages=pages, passwords=pw)
    elif action == "redact":
        areas = args.get("areas") or []
        if not areas and (args.get("query") or args.get("preset")):
            got = await asyncio.to_thread(lambda: pdfsvc.find(src.path, None if args.get("preset") else args.get("query"), passwords=pw, **_search(args, pages)))
            if not got["count"]:
                return _ok("No matches, so nothing was redacted.", {"count": 0})
            if got.get("truncated"):
                raise ToolError(f"More than {got['count']} matches, so nothing was redacted. Redact a few pages at a time with pages.")
            areas, extra = pdfsvc.match_areas(got["matches"]), {"matches": got["count"]}
        elif not areas and not args.get("marked"):
            raise ToolError("redact needs areas, a query or preset to redact every match, or marked: true to apply the redaction marks.")
        mode = "raster" if args.get("mode") == "raster" else "content"
        fn, kw = pdfsvc.redact, dict(passwords=pw, mode=mode, color=str(args.get("color") or "#000000"), overlay=str(args.get("overlay") or "")[:120])
        kw["areas"] = areas
        if areas:
            extra["areas"] = len(areas)
    elif action == "organize":
        n = await asyncio.to_thread(pdfsvc.page_count, src.path, pw)
        items = _organize_items(args, n)
        copied = [i["page"] for i in items if "page" in i]
        twice = {p for p in copied if copied.count(p) > 1}
        if twice and any(f["page"] in twice for f in await asyncio.to_thread(pdfsvc.read_fields, src.path, pw)):
            extra["left"] = "form fields were not copied to the duplicated pages"
        fn, kw = pdfsvc.organize, dict(items=items, resolve=docs.path_of, passwords=pw)
    elif action == "protect":
        if not args.get("password") and not args.get("owner"):
            raise ToolError("protect needs password (and optionally owner and permissions).")
        fn, kw = pdfsvc.protect, dict(password=str(args.get("password") or ""), owner=args.get("owner") or None,
                                     permissions=args.get("permissions") if isinstance(args.get("permissions"), dict) else None, passwords=pw)
    elif action == "unlock":
        fn, kw = pdfsvc.unlock, dict(password=str(args.get("password") or (pw[0] if pw else "")))
    elif action == "metadata":
        fn, kw = pdfsvc.metadata, dict(title=args.get("title"), author=args.get("author"), subject=args.get("subject"), keywords=args.get("keywords"),
                                      strip=bool(args.get("strip")), passwords=pw)
    elif action == "compress":
        fn, kw = pdfsvc.compress, dict(quality=max(10, min(95, int(args.get("quality") or 70))), passwords=pw)
    elif action == "sanitize":
        remove = [str(r) for r in (args.get("remove") or ["metadata", "javascript", "attachments", "private", "thumbnails"])]
        fn, kw = pdfsvc.sanitize, dict(remove=remove, passwords=pw)
    elif action == "fill":
        if not isinstance(args.get("values"), dict) or not args["values"]:
            raise ToolError("fill needs values: {field name: value}. pdf {action: fields} lists the fields.")
        fn, kw = pdfsvc.fill_fields, dict(values={str(k): str(v) for k, v in args["values"].items()}, flatten=bool(args.get("flatten")), passwords=pw)
    elif action == "annotate":
        items = await _annotations(src, args)
        fn, kw = pdfsvc.annotate, dict(annotations=items, flatten=bool(args.get("flatten")), passwords=pw,
                                      author=str(config.read_settings().get("author") or a.name))
    elif action == "form":
        fn, kw = pdfsvc.prepare_form, dict(create=args.get("create") or [], rename=args.get("rename") or {}, delete=args.get("delete") or [], passwords=pw)
    elif action == "merge":
        return await _merge(a, src, args)
    elif actions.get(action) and actions.get(action).run:
        fn, kw = actions.get(action).run, dict(args=args, pages=pages, passwords=pw)
    else:
        raise ToolError(f"Unknown action {action}.")
    label = LABEL[action]
    if src.live:
        protect = action not in ("protect", "unlock")
        positional = [kw.pop(k) for k in ("items", "resolve") if k in kw] if action == "organize" else []
        if action == "redact":
            positional = [kw.pop("areas")]
        res = await _derive(src, fn, *positional, protect=protect, **kw)
        if action == "redact" and extra.get("matches"):
            extra["left"] = await _after_redact(docs.path_of(res["id"]), args, pages, pw)
        if action == "protect":
            guard.keep_protection(res["id"], {"password": kw["password"], "owner": kw.get("owner") or "", "permissions": kw.get("permissions")})
        detail = _detail(res, extra)
        if not land:
            return {"id": res["id"], "label": label, "detail": detail}
        return await _land(a, src, res["id"], label, detail)
    dest = _planned(args, "out", lambda: _target(_out_file(src, args.get("out"), SUFFIX[action]), args))
    positional = [kw.pop(k) for k in ("items", "resolve") if k in kw] if action == "organize" else []
    if action == "redact":
        positional = [kw.pop("areas")]
    work = agent_paths.new_work_dir()
    try:
        tmp = work / dest.final.name
        got = await asyncio.to_thread(lambda: fn(src.path, tmp, *positional, **kw))
        if action == "redact" and extra.get("matches"):
            extra["left"] = await _after_redact(tmp, args, pages, pw)
        out = await asyncio.to_thread(_write, tmp, dest)
    finally:
        agent_paths.drop_work_dir(work)
    res = got if isinstance(got, dict) else {"pages": got}
    return _ok(f"{label}: wrote {out} ({_detail(res, extra)}).", {"path": str(out), **{k: v for k, v in res.items() if isinstance(v, (int, float, str, list, dict))}, **extra})


def _detail(res: dict, extra: dict) -> str:
    n = res.get("pages")
    bits = [f"{n} page{'s' if n != 1 else ''}"] if n is not None else []
    for k, word in (("cropped", "cropped"), ("matches", "matches"), ("areas", "areas redacted"), ("created", "fields added"), ("flattened", "fields flattened"),
                    ("added", "added"), ("deleted", "deleted"), ("fixed", "spelling fixes"), ("recognised", "pages recognised"),
                    ("words", "words"), ("straightened", "straightened"), ("skipped", "skipped")):
        v = res.get(k, extra.get(k))
        if v:
            bits.append(f"{v} {word}")
    if res.get("before") and res.get("after"):
        bits.append(f"{res['before'] // 1024} KB to {res['after'] // 1024} KB")
    removed = res.get("removed")
    if isinstance(removed, dict):
        done = [f"{v} {REMOVED_WORDS.get(k, k)}" for k, v in removed.items() if v]
        bits.append("removed " + ", ".join(done) if done else "removed nothing")
    elif isinstance(res.get("found"), dict):
        found = res["found"]
        bits.append("found and removed " + ", ".join(f"{k.replace('_', ' ')} ({found[k]})" for k in found) if found else "found nothing to remove")
    if extra.get("left"):
        bits.append(str(extra["left"]))
    return ", ".join(bits) or "done"


def _places(found: list[dict]) -> str:
    return ", ".join(f"{f['count']} in {f['place']}" + (f" ({', '.join(f['fields'])})" if f["fields"] else "") for f in found)


def _elsewhere(path, args: dict, pw) -> list[dict]:
    s = _search(args, None)
    rx, check = search_pattern(None if s["preset"] else args.get("query"), regex=s["regex"], preset=s["preset"], case_sensitive=s["case_sensitive"],
                               whole_word=s["whole_word"])
    return text_left(path, rx, check, pw)


async def _after_redact(path, args: dict, pages, pw) -> str:
    still = (await asyncio.to_thread(lambda: pdfsvc.find(path, None if args.get("preset") else args.get("query"), passwords=pw, **_search(args, pages))))["count"]
    left = await asyncio.to_thread(_elsewhere, path, args, pw)
    head = "page content clean" if not still else f"{still} still on the pages"
    if not left:
        return head + ", nothing left in metadata, bookmarks, attachments, form fields or comments"
    return head + ", " + ", ".join(f"{f['count']} left in {f['place']}" + (f" ({', '.join(f['fields'])})" if f["fields"] else "") for f in left) + ", run sanitize"


def _merged_file(src: Source, raw) -> Path:
    out = _abs(raw, must_exist=False, field="out") if raw is not None else src.path.with_name(f"{src.stem}-merged.pdf")
    if out.is_dir():
        out = out / f"{src.stem}-merged.pdf"
    return out


async def _merge(a: Agent, src: Source, args: dict) -> dict:
    paths = [_abs(p, field="paths") for p in args.get("paths") or []]
    if not paths:
        raise ToolError("merge needs paths: the PDFs to append.")
    if not src.live:
        dest = _planned(args, "out", lambda: _target(_merged_file(src, args.get("out")), args))
        work = agent_paths.new_work_dir()
        try:
            tmp = work / dest.final.name
            res = await asyncio.to_thread(pdfsvc.merge, [src.path, *paths], tmp)
            out = await asyncio.to_thread(_write, tmp, dest)
        finally:
            agent_paths.drop_work_dir(work)
        return _ok(f"Merged {len(paths) + 1} files into {out} ({res['pages']} pages).", {"path": str(out), "pages": res["pages"]})
    ids = [src.id]
    for p in paths:
        ids.append(await asyncio.to_thread(docs.put_path, p, p.name, _origin(args, p)))
    try:
        res = await routes.merge({"ids": ids})
    except HTTPException as e:
        raise ToolError(str(e.detail)) from None
    return await _land(a, src, res["id"], LABEL["merge"], f"appended {len(paths)} PDF{'s' if len(paths) != 1 else ''}, {res['pages']} pages")


def _split_ranges(args: dict) -> list[str]:
    ranges = [str(r) for r in (args.get("ranges") or ([args["pages"]] if args.get("pages") else []))]
    if not ranges:
        raise ToolError("split needs ranges, for example [\"1-3\", \"4-\"].")
    return ranges


def _split_files(src: Source, args: dict) -> list[Path]:
    folder = _abs(args.get("out"), must_exist=False, field="out") if args.get("out") is not None else (src.path.parent if not src.live else config.exports_dir())
    if not folder.is_dir():
        raise ToolError(f"split needs out to be an existing folder; {folder} is not one.")
    return [folder / f"{src.stem}-part{k}-{re.sub(r'[^0-9a-z-]+', '_', spec.lower())}.pdf" for k, spec in enumerate(_split_ranges(args), 1)]


async def _export(src: Source, action: str, args: dict, pages) -> dict:
    pw = src.passwords
    if action == "split":
        ranges = _split_ranges(args)
        dests = _planned(args, "split", lambda: [_target(p, args) for p in _split_files(src, args)])
        work = agent_paths.new_work_dir()
        try:
            got = await asyncio.to_thread(pdfsvc.split, src.path, ranges, work / "parts", pw)
            if len(got) != len(dests):
                raise ToolError("split made a different number of files than it planned; nothing was written.")
            final = [str(await asyncio.to_thread(_write, Path(p), d)) for p, d in zip(got, dests)]
        finally:
            agent_paths.drop_work_dir(work)
        return _ok("Wrote " + ", ".join(final), {"paths": final})
    plug = actions.get(action)
    if plug and plug.run:
        dest = _planned(args, "out", lambda: _target(_out_file(src, args.get("out"), plug.suffix or action, plug.ext or ".pdf"), args))
        work = agent_paths.new_work_dir()
        try:
            tmp = work / dest.final.name
            got = await asyncio.to_thread(lambda: plug.run(src.path, tmp, args=args, pages=pages, passwords=pw))
            out = await asyncio.to_thread(_write, tmp, dest)
        finally:
            agent_paths.drop_work_dir(work)
        got = got if isinstance(got, dict) else {}
        return _ok(f"{plug.label}: wrote {out}.{' ' + str(got['say']) if got.get('say') else ''}", {"path": str(out), **{k: v for k, v in got.items() if isinstance(v, (int, float, str, list))}})
    ext = ".docx" if action == "to_docx" else ".pptx"
    dest = _planned(args, "out", lambda: _target(_out_file(src, args.get("out"), "", ext), args))
    work = agent_paths.new_work_dir()
    try:
        tmp = work / dest.final.name
        if action == "to_docx":
            got = await asyncio.to_thread(lambda: pdfsvc.to_docx(src.path, tmp, pages=pages, passwords=pw))
        else:
            got = await asyncio.to_thread(lambda: pdfsvc.to_pptx(src.path, tmp, pages=pages, passwords=pw, text=args.get("text") is not False))
        out = await asyncio.to_thread(_write, tmp, dest)
    finally:
        agent_paths.drop_work_dir(work)
    if action == "to_docx":
        return _ok(f"Wrote {out} ({got['pages']} pages, {got['headings']} headings, {got['paragraphs']} paragraphs, {got['tables']} tables, {got['pictures']} pictures).",
                   {"path": str(out), **got})
    return _ok(f"Wrote {out} ({got['slides']} slide{'s' if got['slides'] != 1 else ''} at {got['width']} by {got['height']} pt, {got['textboxes']} text boxes, "
               f"{got['tables']} tables, {got.get('shapes', 0)} shapes, {got.get('pictures', 0)} pictures).",
               {"path": str(out), **got})


def _attachment_file(src: Source, args: dict) -> Path:
    from app.services.pdf import attach

    name = attach._clean(str(args.get("save") or ""))
    if name in ("", ".", ".."):
        raise ToolError(f"The attached file name {args.get('save')} cannot be saved as a file.")
    dest = _abs(args.get("out"), must_exist=False, field="out") if args.get("out") is not None else config.exports_dir() / name
    return dest / name if dest.is_dir() else dest


async def _save_attachment(src: Source, args: dict, pw) -> dict:
    from app.services.pdf import attach

    dest = _planned(args, "out", lambda: _target(_attachment_file(src, args), args))
    name, data = await asyncio.to_thread(lambda: attach.get_file(src.path, name=str(args["save"]), passwords=pw))
    work = agent_paths.new_work_dir()
    try:
        tmp = work / dest.final.name
        tmp.write_bytes(data)
        out = await asyncio.to_thread(_write, tmp, dest)
    finally:
        agent_paths.drop_work_dir(work)
    got = await asyncio.to_thread(attach.listing, src.path, pw)
    return _ok(f"Saved {name} to {out} ({len(data)} bytes).", {"path": str(out), **got})


async def _read(src: Source, action: str, args: dict, pages) -> dict:
    pw = src.passwords
    if action == "info":
        info = await asyncio.to_thread(pdfsvc.info, src.path, pw)
        info["name"] = src.name
        return _ok(json.dumps(info, ensure_ascii=False, default=str)[:6000], {"pages": info.get("pages"), "locked": info.get("locked")})
    if action == "text":
        got = await asyncio.to_thread(pdfsvc.extract_text, src.path, pages, pw)
        return _ok(_text_out("\n\n".join(f"## Page {x.get('page')}\n{x.get('text', '')}" for x in got)))
    if action == "images":
        got = await asyncio.to_thread(lambda: pdfsvc.extract_images(src.path, pages, pw, name=src.name))
        lines = [f"p{x['page']} · {x['id']} · {x['w']}x{x['h']} · {x['mime']}" for x in got]
        return _ok("\n".join(lines) + (f"\nSaved in {config.media_dir()}" if got else "No pictures."), {"images": [{"id": x["id"], "page": x["page"], "w": x["w"], "h": x["h"]} for x in got]})
    if action == "tables":
        got = await asyncio.to_thread(pdfsvc.extract_tables, src.path, pages, pw)
        parts = []
        for x in got:
            rows = [x.get("header") or []] + (x.get("rows") or [])[:30]
            parts.append(f"p{x.get('page')}:\n" + "\n".join("| " + " | ".join(str(c) for c in r) + " |" for r in rows))
        return _ok(_text_out("\n\n".join(parts)) or "No tables.", {"tables": len(got)})
    if action == "find":
        got = await asyncio.to_thread(lambda: pdfsvc.find(src.path, None if args.get("preset") else args.get("query"), passwords=pw, **_search(args, pages)))
        lines = [f"p{m['page']} · {m['text']} · {m['context']}" for m in got["matches"][:200]]
        head = f"{got['count']} match{'es' if got['count'] != 1 else ''} on {got['pages']} page{'s' if got['pages'] != 1 else ''}"
        others = await asyncio.to_thread(_elsewhere, src.path, args, pw)
        if others:
            head += f"; also {_places(others)}, which redact does not reach (sanitize removes them)"
        return _ok(head + (":\n" + "\n".join(lines) if lines else "."), {"count": got["count"], "truncated": got["truncated"], "matches": got["matches"][:500],
                                                                          "elsewhere": others})
    if action == "comments":
        got = await asyncio.to_thread(pdfsvc.comments, src.path, pw)
        lines = [f"p{c['page']} · {c['label']}{' · ' + c['author'] if c.get('author') else ''} · {c['status']} · {_clip(c.get('text') or '', 120)}"
                 + "".join(f"\n    reply {r.get('author') or ''}: {_clip(r.get('text') or '', 120)}" for r in c.get("replies") or []) for c in got[:300]]
        return _ok("\n".join(lines) or "No comments.", {"count": len(got)})
    if action == "fields":
        got = await asyncio.to_thread(pdfsvc.read_fields, src.path, pw)
        lines = [f"{f['name']} · {f['type']} · p{f['page']} · value {f.get('value')!r}{' · options ' + ', '.join(f['options']) if f.get('options') else ''}" for f in got]
        return _ok("\n".join(lines) or "No form fields.", {"fields": [{"name": f["name"], "type": f["type"], "page": f["page"], "value": f.get("value")} for f in got]})
    if action == "hidden":
        got = await asyncio.to_thread(pdfsvc.scan_hidden, src.path, pw)
        return _ok("\n".join(f"{it['key']} · {it['count']}{' · ' + it['note'] if it.get('note') else ''}" for it in got), {"items": got})
    if action == "attachments" and args.get("save"):
        return await _save_attachment(src, args, pw)
    if action == "compare":
        other = _abs(args.get("other"), field="other")
        got = await asyncio.to_thread(lambda: pdfsvc.compare(src.path, other, passwords=pw, other_is_newer=bool(args.get("otherIsNewer")), pictures=bool(args.get("pictures"))))
        s = got["summary"]
        lines = [f"{c['kind']} · p{c.get('page')} · {_clip(c.get('before') or '', 80)} -> {_clip(c.get('after') or '', 80)}" for c in got["changes"][:200]]
        return _ok(f"{s['changed']} pages changed, {s['added']} added, {s['removed']} removed, {s['same']} the same; {len(got['changes'])} differences:\n" + "\n".join(lines),
                   {"summary": s, "count": len(got["changes"])})
    plug = actions.get(action)
    if plug and plug.run:
        text, data = await asyncio.to_thread(lambda: plug.run(src.path, args=args, pages=pages, passwords=pw))
        return _ok(_text_out(str(text)), data if isinstance(data, dict) else None)
    raise ToolError(f"Unknown action {action}.")


async def t_get_context(a: Agent, args: dict) -> dict:
    win = bridge.window_doc()
    allowed = access() == "allowed" or any(c.agents for c in bridge.windows())
    lines = [f"formpdf {config.VERSION} · engine 127.0.0.1:{config.port()} · data {config.data_dir()}"]
    if bridge.window_connected():
        lines.append(f"Window: open · agents {'allowed' if allowed else 'not allowed yet (your first change asks the person)'}")
        lines.append(f"Open PDF: {win['name']} · id {win['id']} · key {win.get('key')} · {win['pages']} pages · on page {win.get('page')} · tab {win.get('tab')}"
                     f"{' · unsaved changes' if win.get('dirty') else ''}{' · last change by an agent' if win.get('agentTurn') else ''}" if win else "Open PDF: none (open_pdf {path} opens one)")
    else:
        lines.append("Window: none open (headless: reading works; changing calls need agents already allowed, otherwise ask the person to open formpdf and allow agents; open_pdf opens PDFs in the engine; changes are kept as versions until save)")
    for e in sorted(OPEN.values(), key=lambda e: -e["at"])[:10]:
        if not win or e["key"] != win.get("key"):
            lines.append(f"Agent-opened: {e['name']} · id {e['id']} · key {e['key']} · {len(e['history'])} version{'s' if len(e['history']) != 1 else ''}")
    recent = docs.recent()[:10]
    if recent:
        lines.append("Recent: " + "; ".join(f"{r['name']} ({r['pages']} p, id {r['id']})" for r in recent))
    from app.services.pdf import ocr

    ocr_st = ocr.status()
    lines.append("OCR: installed" if ocr_st["available"] else f"OCR: not installed ({ocr_st['reason']})")
    from app.services import ai

    for q in ai.waiting():
        if q.get("kind") == "alt":
            lines.append(f"Alternate text request waiting: id {q['id']} · {q['name']} (doc {q['doc']}) · {q['question']}")
            continue
        lines.append(f"Question waiting in the Assistant tab: id {q['id']} · {q['name']} (doc {q['doc']}) · {q['question'][:300]} "
                     f"(read the PDF, then answer_question {{id, text}} citing pages as [p. N])")
    office_st = office.status()
    lines.append("Office files: LibreOffice found (open_pdf and merge accept .docx, .pptx, .xlsx and similar)" if office_st["available"]
                 else "Office files: LibreOffice not installed (ask the person to install it to convert .docx, .pptx and .xlsx)")
    folders = [str(f) for f in agent_paths.granted()]
    lines.append("Folders agents may use without a question: " + "; ".join(folders) + ". Any other file is asked about in the window each time; an existing file is never replaced unless overwrite is true.")
    return _ok("\n".join(lines), {"window": bridge.window_connected(), "agentsAllowed": allowed, "outsideAgents": access(), "doc": win, "open": list(OPEN.values())[:10], "recent": recent,
                                  "ocr": ocr_st["available"], "office": office_st["available"], "agentFolders": folders})


def _seen() -> list[dict]:
    return sorted((dict(v) for v in SEEN.values()), key=lambda c: -c["last"])


async def t_get_agent_access(a: Agent, args: dict) -> dict:
    mode, seen = access(), _seen()
    return _ok(f"Outside agents are {mode} (ask: the person is asked before an agent's first change; allowed; blocked: every call is refused). "
               f"{len(seen)} agent{'s' if len(seen) != 1 else ''} seen since formpdf started" + (": " + ", ".join(c["name"] for c in seen) if seen else "") + ".",
               {"outsideAgents": mode, "clients": seen})


async def t_open_pdf(a: Agent, args: dict) -> dict:
    p = _abs(args.get("path"))
    if not p.is_file():
        raise ToolError(f"{p} is not a file.")
    with open(p, "rb") as fh:
        head = fh.read(1024)
    if b"%PDF-" not in head and office.is_office(p.name):
        try:
            data = await asyncio.to_thread(office.convert, await asyncio.to_thread(p.read_bytes), p.name)
        except ValueError as e:
            raise ToolError(str(e)) from None
        origin: str | None = None
        name = f"{p.stem}.pdf"
        doc_id = await asyncio.to_thread(docs.put_bytes, data, name, origin)
    elif b"%PDF-" not in head:
        raise ToolError(f"{p.name} is not a PDF or an Office file.")
    else:
        origin, name = _origin(args, p), p.name
        doc_id = await asyncio.to_thread(docs.put_path, p, name, origin)
    info = await asyncio.to_thread(pdfsvc.info, docs.path_of(doc_id), routes._pw(doc_id))
    entry = docs.remember(doc_id, info.get("pages", 0))
    OPEN.pop(entry["key"], None)
    _track(entry["key"], doc_id, "Open", None, name)
    head = f"{name}{f' (converted from {p.name} by LibreOffice)' if origin is None else ''} · id {doc_id} · key {entry['key']} · {info.get('pages', 0)} pages{' · password protected' if info.get('locked') else ''}"
    if bridge.window_connected():
        res = await bridge.window_call("open", {"id": doc_id}, 60)
        if res and res.get("isError"):
            return _fail(f"Opened {head} in the engine, but the window did not switch: {res['content'][0]['text']}")
        return _ok(f"Opened {head} in the formpdf window.", {"id": doc_id, "key": entry["key"], "pages": info.get("pages", 0), "window": True})
    return _ok(f"Opened {head} in the engine (no window is open). pdf actions without a path now work on it.", {"id": doc_id, "key": entry["key"], "pages": info.get("pages", 0), "window": False})


async def t_pdf(a: Agent, args: dict) -> dict:
    action = args.get("action")
    if action not in ACTIONS:
        raise ToolError("action is one of " + ", ".join(ACTIONS) + ".")
    if action == "merge" and args.get("out") and not args.get("path") and not args.get("doc"):
        paths = [_abs(p, field="paths") for p in args.get("paths") or []]
        mixed = any(p.suffix.lower() != ".pdf" for p in paths)
        if len(paths) < 2 and not mixed:
            raise ToolError("merge with out needs paths: two or more PDFs, merged in the order given (or Office files and pictures, one or more).")
        dest = _planned(args, "out", lambda: _target(_abs(args.get("out"), must_exist=False, field="out"), args))
        work = agent_paths.new_work_dir()
        try:
            tmp = work / dest.final.name
            if mixed:
                try:
                    items = [(p.name, await asyncio.to_thread(agent_paths.read_bytes, p)) for p in paths]
                    res = await asyncio.to_thread(pdfsvc.from_files, items, tmp, page=str(args.get("page") or "fit"), title=dest.final.stem)
                except (OSError, ValueError, pdfsvc.Locked) as exc:
                    return _fail(f"pdf merge failed: {_clip(str(exc), 300)}")
            else:
                res = await asyncio.to_thread(pdfsvc.merge, paths, tmp)
            out = await asyncio.to_thread(_write, tmp, dest)
        finally:
            agent_paths.drop_work_dir(work)
        if mixed:
            conv = f", {res['documents']} converted by LibreOffice" if res.get("documents") else ""
            return _ok(f"Made {out} ({res['pages']} page{'s' if res['pages'] != 1 else ''}) from {len(paths)} file{'s' if len(paths) != 1 else ''}{conv}.", {"path": str(out), "pages": res["pages"]})
        return _ok(f"Merged {len(paths)} files into {out} ({res['pages']} pages).", {"path": str(out), "pages": res["pages"]})
    src = _source(args)
    pages = _pages(args.get("pages"))
    try:
        if action in READ_ACTIONS:
            return await _read(src, action, args, pages)
        if action in EXPORT_ACTIONS:
            return await _export(src, action, args, pages)
        return await _change(a, src, action, args, pages)
    except ToolError:
        raise
    except pdfsvc.Locked as exc:
        return _fail(f"pdf {action} failed: {exc} (pdf {{action: unlock, password}} on the open PDF, or ask the person).")
    except Exception as exc:
        return _fail(f"pdf {action} failed: {type(exc).__name__}: {_clip(str(exc), 300)}")


async def t_render_pages(a: Agent, args: dict) -> dict:
    src = _source(args)
    width = max(400, min(3200, int(args.get("width") or 1600)))
    data, idx = await asyncio.to_thread(pdfsvc.contact_sheet, src.path, _pages(args.get("pages")), src.passwords, width)
    n = await asyncio.to_thread(pdfsvc.page_count, src.path, src.passwords)
    more = f" (first 12 of the pages asked for)" if args.get("pages") and len(pdfsvc.parse_pages(_pages(args.get("pages")), n)) > 12 else ""
    return {"content": [{"type": "text", "text": f"{src.name}: pages {', '.join(map(str, idx))} of {n}{more}."},
                        {"type": "image", "data": base64.b64encode(data).decode("ascii"), "mimeType": "image/png"}],
            "structuredContent": {"pages": idx, "total": n}}


async def t_extract(a: Agent, args: dict) -> dict:
    kind = args.get("kind")
    if kind not in ("text", "tables", "images"):
        raise ToolError("kind is text, tables or images.")
    return await _read(_source(args), kind, args, _pages(args.get("pages")))


def _save_file(args: dict) -> Path:
    src = _source({k: v for k, v in args.items() if k != "path"})
    name = docs.meta(src.id).get("name") or f"{src.id}.pdf"
    dest = _abs(args.get("path"), must_exist=False) if args.get("path") is not None else config.exports_dir() / name
    if dest.is_dir():
        dest = dest / name
    return dest if dest.suffix.lower() == ".pdf" else dest.with_name(dest.name + ".pdf")


async def t_save(a: Agent, args: dict) -> dict:
    src = _source({k: v for k, v in args.items() if k != "path"})
    dest = _planned(args, "out", lambda: _target(_save_file(args), args))
    if dest.final.is_file() and await asyncio.to_thread(guard.encrypted, dest.final) and not guard.encrypted(docs.path_of(src.id)):
        raise ToolError(f"{dest.final.name} is protected, and this copy has no password or restrictions. Save it under another "
                        "name, or use protect first.")
    out = await asyncio.to_thread(_write, docs.path_of(src.id), dest)
    res = {"path": str(out), "bytes": os.path.getsize(docs.path_of(src.id))}
    docs.update_meta(src.id, saved=str(out))
    await asyncio.to_thread(guard.saw, src.id, Path(out))
    if src.window:
        await bridge.window_call("saved", {"id": src.id}, 20)
    return _ok(f"Saved {src.name} to {res['path']} ({res['bytes'] // 1024} KB).", res)


async def t_answer_question(a: Agent, args: dict) -> dict:
    from app.services import ai

    qid, text = str(args.get("id") or ""), str(args.get("text") or "").strip()
    if not text:
        raise ToolError("text is the answer to show the person.")
    item = ai.PENDING.get(qid)
    if item is None:
        raise ToolError("There is no waiting question with that id; call get_context for the current ones.")
    texts = await asyncio.to_thread(pdfsvc.extract_text, docs.path_of(item["doc"]), None, routes._pw(item["doc"]))
    if item.get("kind") == "alt":
        from app.services import alttext

        try:
            n = len(alttext.parse_answer(text))
        except ValueError as e:
            raise ToolError(f"{e}: answer with JSON mapping each figure id to its alternate text or DECORATIVE.") from None
        ai.give_answer(qid, text[:40000], [])
        return _ok(f"{n} alternate text draft{'s' if n != 1 else ''} handed to the window; the person reviews and saves each in Accessibility > Alternate text.",
                   {"id": qid, "drafts": n})
    done = ai.give_answer(qid, text[:40000], texts)
    shown = False
    if bridge.window_connected():
        res = await bridge.window_call("ai-answer", {"id": qid, "doc": item["doc"], "answer": done["answer"], "citations": done["citations"], "agent": a.name}, 15)
        shown = bool(res and not res.get("isError"))
    bad = [c for c in done["citations"] if c["quote"] and not c["verified"]]
    note = f" {len(bad)} quote{'s' if len(bad) != 1 else ''} could not be found on the cited page; check them." if bad else ""
    return _ok(f"Answer {'shown in the Assistant tab' if shown else 'saved; the window shows it when it asks again'} with {len(done['citations'])} citations.{note}",
               {"id": qid, "citations": done["citations"], "shown": shown})


async def t_undo(a: Agent, args: dict) -> dict:
    src = _source(args)
    if src.window:
        res = await bridge.window_call("undo-turn", {}, 60)
        return res or _fail("The window did not answer.")
    entry = OPEN.get(src.key or "")
    hist = entry["history"] if entry else []
    if len(hist) < 2 or not hist[-1].get("turn"):
        return _ok("Nothing of yours to undo on this PDF.")
    turn = hist[-1]["turn"]
    n = 0
    while len(hist) > 1 and hist[-1].get("turn") == turn:
        hist.pop()
        n += 1
    entry["id"] = hist[-1]["id"]
    docs.remember(entry["id"], await asyncio.to_thread(pdfsvc.page_count, docs.path_of(entry["id"]), routes._pw(entry["id"])))
    return _ok(f"Undid your last turn ({n} change{'s' if n != 1 else ''}); the open PDF is back to {hist[-1]['label']}.", {"id": entry["id"]})


async def t_list_commands(a: Agent, args: dict) -> dict:
    items = cmdcat.search(args.get("group"), args.get("text"))
    if not cmdcat.catalogue():
        return _fail("formpdf has not listed its commands yet: the window must be opened once (./formpdf or the desktop app).")
    rows = [f"{c['id']} · {c.get('label', '')}{' [' + ', '.join(c.get('keys') or []) + ']' if c.get('keys') else ''}{'' if c.get('enabled', True) else ' (unavailable: ' + str(c.get('why') or '') + ')'}" for c in items]
    live = "" if bridge.window_connected() else "\nThe window is closed right now; run_command needs it open."
    return _ok(f"{len(items)} commands:\n" + "\n".join(rows) + live, {"commands": items})


async def t_describe_command(a: Agent, args: dict) -> dict:
    c = cmdcat.find(str(args.get("id") or ""))
    if c is None:
        guess = cmdcat.near(str(args.get("id") or ""))
        return _fail(f"No command {args.get('id')}." + (f" Did you mean {', '.join(guess)}?" if guess else " list_commands gives every id."))
    return _ok(json.dumps(c, ensure_ascii=False), {"command": c})


async def t_run_command(a: Agent, args: dict) -> dict:
    cid = str(args.get("id") or "")
    params = args.get("params") if isinstance(args.get("params"), dict) else {}
    out = await cmdcat.run(cid, params)
    return _ok(f"Ran {out.get('label') or cid}.", out) if out.get("ok") else _fail(str(out.get("error") or f"{cid} failed"))


async def t_run_commands(a: Agent, args: dict) -> dict:
    steps = [s for s in args.get("steps") or [] if isinstance(s, dict) and s.get("id")]
    results = []
    for s in steps:
        out = await cmdcat.run(str(s["id"]), s.get("params") if isinstance(s.get("params"), dict) else {})
        results.append({"id": s["id"], **out})
        if not out.get("ok") and args.get("stopOnError", True):
            return _fail(f"Stopped at {s['id']}: {out.get('error')}")
    return _ok(f"Ran {len(results)} commands.", {"results": results})


async def _window_tool(name: str, args: dict, timeout: float) -> dict:
    if not bridge.window_connected():
        return _fail("The formpdf window is not open, and extensions run only in the window. Ask the person to open formpdf, then retry.")
    res = await bridge.window_call(name, args, timeout)
    return res or _fail("The formpdf window did not answer.")


async def t_extensions_list(a: Agent, args: dict) -> dict:
    return await _window_tool("extensions-list", {}, 20)


async def t_extension_command(a: Agent, args: dict) -> dict:
    if not args.get("id") or not args.get("command"):
        raise ToolError("extension_command needs id and command; extensions_list gives them.")
    return await _window_tool("extension-command", {"id": str(args["id"]), "command": str(args["command"]), "args": args.get("args") if isinstance(args.get("args"), dict) else {}}, 300)


HANDLERS = {name[2:]: fn for name, fn in globals().items() if name.startswith("t_") and callable(fn)}


def _unstring(args: dict) -> dict:
    out = {}
    for k, v in args.items():
        if isinstance(v, str) and v.lstrip()[:1] in ("[", "{"):
            try:
                v = json.loads(v)
            except ValueError:
                pass
        out[k] = v
    return out


_JSON_TYPES = {"string": str, "integer": int, "number": (int, float), "boolean": bool, "array": list, "object": dict}
PATH_KEYS = {"compare": ("other",), "carry_comments": ("from",), "import_xfdf": ("xfdf",), "pdfx": ("profile",), "translate": ("xliff",)}
ITEM_LISTS = ("add", "update")
SOURCE_TOOLS = ("open_pdf", "pdf", "render_pages", "extract")


def _type_ok(value, wanted) -> bool:
    for t in wanted if isinstance(wanted, list) else [wanted]:
        if t in ("integer", "number") and isinstance(value, bool):
            continue
        if isinstance(value, _JSON_TYPES.get(t, object)):
            return True
    return False


def _bad_args(name: str, args: dict) -> str | None:
    schema = next(t["inputSchema"] for t in TOOLS if t["name"] == name)
    props, required = schema["properties"], schema.get("required") or []
    takes = ", ".join(props) or "no arguments"
    unknown = sorted(k for k in args if k not in props)
    if unknown:
        return f"{name} does not take {', '.join(unknown)}. It takes: {takes}."
    missing = [k for k in required if args.get(k) is None]
    if missing:
        return f"{name} needs {', '.join(missing)}. It takes: {takes}."
    for key, value in args.items():
        spec = props[key]
        if value is None:
            continue
        if "type" in spec and not _type_ok(value, spec["type"]):
            wanted = spec["type"] if isinstance(spec["type"], list) else [spec["type"]]
            return f"{name}: {key} must be {' or '.join(wanted)}."
        if "enum" in spec and value not in spec["enum"]:
            return f"{name}: {key} is one of {', '.join(str(x) for x in spec['enum'])}."
    return None


def _action_inputs(action, args: dict, base: tuple, found: list) -> None:
    def at(loc: tuple, raw, field: str) -> None:
        found.append((loc, _abs(raw, field=field)))

    if "paths" in args:
        raw = args["paths"]
        for i, p in enumerate(raw if isinstance(raw, list) else [raw]):
            at(base + (("paths", i) if isinstance(raw, list) else ("paths",)), p, "paths")
    for key in PATH_KEYS.get(action, ()):
        if key in args:
            at(base + (key,), args[key], key)
    for key in ITEM_LISTS:
        for i, item in enumerate(args.get(key) if isinstance(args.get(key), list) else []):
            if isinstance(item, dict) and "path" in item:
                at(base + (key, i, "path"), item["path"], f"{key}[{i}].path")
    if action == "run_list" and isinstance(args.get("steps"), list):
        for i, step in enumerate(args["steps"]):
            if isinstance(step, dict) and isinstance(step.get("args"), dict):
                _action_inputs(step.get("action"), step["args"], base + ("steps", i, "args"), found)


FILE_KEYS = ("path", "paths", "out", "save", "overwrite", "list")


def _inline_list(name: str, args: dict) -> dict:
    if name != "pdf" or args.get("action") != "run_list" or args.get("steps") or not args.get("list"):
        return args
    from app.services import lists

    try:
        steps = lists.get(str(args["list"]))["steps"]
    except ValueError as exc:
        raise ToolError(str(exc)) from None
    return {**{k: v for k, v in args.items() if k != "list"}, "steps": steps}


def takes_files(action, args: dict) -> bool:
    if not isinstance(args, dict):
        return False
    if any(k in args for k in (*FILE_KEYS, *PATH_KEYS.get(action, ()))) or action == "run_list":
        return True
    if any(isinstance(item, dict) and "path" in item for key in ITEM_LISTS for item in (args.get(key) if isinstance(args.get(key), list) else [])):
        return True
    return any(isinstance(s, dict) and takes_files(s.get("action"), s.get("args") or {}) for s in (args.get("steps") if isinstance(args.get("steps"), list) else []))


def _inputs(name: str, args: dict) -> list[tuple[tuple, Path]]:
    found: list[tuple[tuple, Path]] = []
    if name in SOURCE_TOOLS and "path" in args:
        found.append((("path",), _abs(args["path"])))
    if name == "pdf":
        _action_inputs(args.get("action"), args, (), found)
    for _, p in found:
        if not p.is_file():
            raise ToolError(f"{p} is not a file.")
    return found


def _writes(name: str, args: dict) -> dict:
    if name == "save":
        return {"out": _target(_save_file(args), args)}
    if name != "pdf":
        return {}
    action = args.get("action")
    if action == "merge" and args.get("out") is not None and not args.get("path") and not args.get("doc"):
        return {"out": _target(_abs(args.get("out"), must_exist=False, field="out"), args)}
    if action == "attachments" and args.get("save"):
        return {"out": _target(_attachment_file(_source(args), args), args)}
    if action in READ_ACTIONS or action not in ACTIONS:
        return {}
    src = _source(args)
    if action == "split":
        return {"split": [_target(p, args) for p in _split_files(src, args)]}
    if action in EXPORT_ACTIONS:
        plug = actions.get(action)
        if plug and plug.run:
            return {"out": _target(_out_file(src, args.get("out"), plug.suffix or action, plug.ext or ".pdf"), args)}
        return {"out": _target(_out_file(src, args.get("out"), "", ".docx" if action == "to_docx" else ".pptx"), args)}
    if src.live:
        return {}
    if action == "merge":
        return {"out": _target(_merged_file(src, args.get("out")), args)}
    return {"out": _target(_out_file(src, args.get("out"), SUFFIX[action]), args)}


def _placed(args, loc: tuple, value):
    if not loc:
        return value
    head, rest = loc[0], loc[1:]
    if isinstance(args, list):
        return [_placed(v, rest, value) if i == head else v for i, v in enumerate(args)]
    if isinstance(args, dict):
        return {k: (_placed(v, rest, value) if k == head else v) for k, v in args.items()}
    return value


def _all_writes(writes: dict) -> list[agent_paths.Target]:
    return [t for v in writes.values() for t in (v if isinstance(v, list) else [v])]


async def call_tool(a: Agent, name: str, args: dict) -> dict:
    args = _unstring(args)
    _note(a)
    if access() == "blocked":
        return _fail(BLOCKED)
    bad = _bad_args(name, args)
    if bad:
        return _fail(bad)
    try:
        args = _inline_list(name, args)
        inputs = _inputs(name, args)
        writes = _writes(name, args)
        idents = [agent_paths.file_identity(p) for _, p in inputs]
    except agent_paths.BadPath as exc:
        return _fail(str(exc))
    except (ToolError, OSError) as exc:
        return _fail(str(exc))
    except docs.NotFound:
        return _fail("That PDF is no longer in formpdf's working copies. Call get_context, or open it again.")
    targets = _all_writes(writes)
    private = [p for p in [*(Path(i[0]) for i in idents), *(t.final for t in targets)] if agent_paths.engine_private(p)]
    if private:
        return _fail(f"{private[0]} is one of formpdf's own files; agents may not read or write it.")
    away = [Path(i[0]) for i in idents if not agent_paths.inside(i[0])]
    away += [t.final for t in targets if t.replaces or not agent_paths.inside(t.final)]
    away = list(dict.fromkeys(away))
    if away or _mutating(name, args):
        refused = await _consent(a, name, args, away, [t.final for t in targets])
        if refused:
            return _fail(refused)
    work = agent_paths.new_work_dir()
    gated = agent_paths.gate([*agent_paths.granted(), work])
    try:
        origins = {}
        for (loc, p), ident in zip(inputs, idents):
            copy = await asyncio.to_thread(agent_paths.snapshot, p, ident, work, config.MAX_UPLOAD_BYTES)
            origins[str(copy)] = ident[0]
            args = _placed(args, loc, str(copy))
        return await HANDLERS[name](a, {**args, PLAN: Plan(writes, origins)})
    except (ToolError, agent_paths.OutsideAgentFolders, agent_paths.BadPath) as exc:
        return _fail(str(exc))
    except docs.NotFound:
        return _fail("That PDF is no longer in formpdf's working copies. Call get_context, or open it again.")
    except (ValueError, TypeError, KeyError) as exc:
        return _fail(f"{name}: bad arguments ({type(exc).__name__}: {_clip(str(exc), 200)}).")
    except Exception as exc:
        return _fail(f"{name} failed: {type(exc).__name__}: {_clip(str(exc), 300)}")
    finally:
        agent_paths.ungate(gated)
        agent_paths.drop_work_dir(work)


def prompt_text(args: dict) -> str:
    path = str(args.get("path") or "").strip()
    job = str(args.get("job") or "").strip()
    return "\n".join([
        "Do this PDF job in formpdf (MCP server formpdf).",
        f"PDF: {path or 'ask the person which PDF, as an absolute path'}",
        f"Job: {job or 'ask the person what to do'}",
        "", "Steps:", "1. get_context.", "2. open_pdf {path} unless it is already the open PDF.",
        "3. Do the job with the pdf tool (see resource formpdf://guide for the actions); run find before any redact and say what will go.",
        "4. render_pages on the pages you changed and look at them; fix anything wrong.",
        "5. Tell the person what changed; save only if they asked for a file. undo reverts your turn.",
    ])


@router.post("/mcp")
async def mcp(request: Request) -> Response:
    if not local_origin(request.headers.get("origin")):
        return Response(status_code=403, content=json.dumps(_err(None, -32600, "Origin not allowed")), media_type="application/json")
    try:
        msg = json.loads(await request.body())
    except ValueError:
        return Response(content=json.dumps(_err(None, -32700, "Parse error")), media_type="application/json", status_code=400)
    if isinstance(msg, list):
        return Response(content=json.dumps(_err(None, -32600, "Batches are not supported")), media_type="application/json", status_code=400)
    if not isinstance(msg, dict):
        return Response(content=json.dumps(_err(None, -32600, "Invalid request")), media_type="application/json", status_code=400)
    req_id, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
    if req_id is None:
        return Response(status_code=202)
    meta = params.get("_meta") or {}
    version = meta.get("io.modelcontextprotocol/protocolVersion") or request.headers.get("mcp-protocol-version") or "2025-11-25"
    modern = version == "2026-07-28"
    headers = {}
    if method == "initialize":
        asked = params.get("protocolVersion")
        sid = uuid.uuid4().hex
        while len(SESSIONS) > 500:
            SESSIONS.pop(next(iter(SESSIONS)))
        who = params.get("clientInfo") or {}
        SESSIONS[sid] = Agent(sid, request.headers.get("x-formpdf-agent", "").strip()[:80] or str(who.get("title") or who.get("name") or "").strip()[:80] or "agent")
        headers["Mcp-Session-Id"] = sid
        out = _res(req_id, {"protocolVersion": asked if asked in VERSIONS + LEGACY else VERSIONS[1], "capabilities": CAPS, "serverInfo": SERVER, "instructions": INSTRUCTIONS}, False)
    elif version not in VERSIONS + LEGACY:
        out = _err(req_id, -32602, f"Unsupported protocol version {version}; supported: {', '.join(VERSIONS)}")
    elif method == "server/discover":
        out = _res(req_id, {"supportedVersions": VERSIONS, "capabilities": CAPS, "_meta": {"io.modelcontextprotocol/serverInfo": SERVER}, "instructions": INSTRUCTIONS}, True)
    elif method == "ping":
        out = _res(req_id, {}, modern)
    elif method == "tools/list":
        out = _res(req_id, {"tools": TOOLS}, modern)
    elif method == "tools/call":
        name, args = params.get("name"), params.get("arguments") or {}
        if name not in NAMES or not isinstance(args, dict):
            out = _err(req_id, -32602, f"No tool named {name}")
        else:
            out = _res(req_id, await call_tool(_agent(request, params), name, args), modern)
    elif method == "resources/list":
        out = _res(req_id, {"resources": RESOURCES}, modern)
    elif method == "resources/templates/list":
        out = _res(req_id, {"resourceTemplates": []}, modern)
    elif method == "resources/read":
        uri = params.get("uri")
        if uri == "formpdf://guide":
            out = _res(req_id, {"contents": [{"uri": uri, "mimeType": "text/markdown", "text": GUIDE}]}, modern)
        else:
            out = _err(req_id, -32002, f"Resource not found: {uri}")
    elif method == "prompts/list":
        out = _res(req_id, {"prompts": PROMPTS}, modern)
    elif method == "prompts/get":
        if params.get("name") == "pdf-job":
            out = _res(req_id, {"description": PROMPTS[0]["description"], "messages": [{"role": "user", "content": {"type": "text", "text": prompt_text(params.get("arguments") or {})}}]}, modern)
        else:
            out = _err(req_id, -32602, f"No prompt named {params.get('name')}")
    else:
        out = _err(req_id, -32601, f"Method not found: {method}")
    return Response(content=json.dumps(out, ensure_ascii=False), media_type="application/json", headers=headers)


@router.get("/api/mcp/status")
def mcp_status() -> dict:
    return {"endpoint": config.engine_url() + "/mcp", "tools": len(TOOLS), "versions": VERSIONS, "outsideAgents": access(), "clients": _seen()}


@router.get("/mcp")
def mcp_get() -> Response:
    return Response(status_code=405, headers={"Allow": "POST, DELETE"})


@router.delete("/mcp")
def mcp_delete(request: Request) -> Response:
    SESSIONS.pop(request.headers.get("mcp-session-id") or "", None)
    return Response(status_code=204)


def _res(req_id, result: dict, modern: bool) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "result": {**result, **({"resultType": "complete"} if modern else {})}}


def _err(req_id, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}
