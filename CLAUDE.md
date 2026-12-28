# formpdf for Claude Code

Two jobs happen in this repo: doing PDF work with formpdf, and developing formpdf itself.

## PDF work

The formpdf MCP server is configured in .mcp.json (http://127.0.0.1:8198/mcp). Start the app with `./formpdf` so changes appear live in the window. Workflow:

1. get_context: is the window open, which PDF is open, are agents allowed.
2. open_pdf {path} to put a PDF in front of the person, or pass `path` to a pdf action to work on a file without the window (a changing call with no window open is refused unless the person already allowed agents; reading works).
3. pdf {action, ...} for the job (info, text, find, header_footer, page_numbers, watermark, crop, redact, organize, protect, compress, to_docx, to_pptx and the rest). Without a path, a changing action edits the open PDF live and the person can undo your whole turn.
4. render_pages {pages} and look at the contact sheet before you say it is done; extract {kind} for text, tables or pictures.
5. save {path} only when the person asked for a file; otherwise leave the edited working copy for them to review and save.
6. Anything else the window can do (zoom, go to a page, switch tab, open a tool): list_commands, describe_command, run_command or run_commands. `./formpdf cli list` shows the same catalogue.

Inside the app, Ctrl or Cmd+J opens the agent dock: terminals, Claude Code connected to formpdf without the consent prompt, and a Chat tab running `claude -p`. The dock is the family's shared module in `frontend/src/dock/`, checked against its `MANIFEST.json`; version 2.4.2 was made here and FormVis still has to take it.

Load `.claude/skills/formpdf-harness` for the full loop, every action with its arguments, verification by rendering, and handoff. The MCP resource formpdf://guide is the short version. For work on the codebase itself, load `.claude/skills/formpdf-skillset`.

## Developing formpdf

- Engine: backend/ (FastAPI, Python 3.12, venv at backend/venv, port 8198). Frontend: frontend/ (vanilla TypeScript, Vite on 5198 with host false). Desktop: src-tauri/, built start to finish by ./build_app (build_app.bat on Windows).
- Commands: every window action is a Command in ui/commands.ts with group, description, when, params, mutates and risky; automation/catalogue.ts mirrors them to /api/commands. Add new actions as commands so agents and the CLI get them too.
- Edits are surgical, one region at a time; no scripted edits. Near-zero comments: rationale goes in frontend/HASHOUT_LOG.md and backend/HASHOUT_LOG.md.
- No emoji, no em dashes in markdown, icons are inline currentColor SVG in ui/icons.ts, z-index only from tokens.css.
- Zero DOM flash: patch nodes, never rebuild a live container; verify under 4x CPU and network throttling.
- Tests live in `tests/` folders and run in CI; write only tests this plan or its successor names. The plan is `FAMILY_TEST_PLAN.md` in the formai_dev sidecar; `cd backend && python -m pytest tests` runs them. Licences stay permissive (no PyMuPDF, pdf2docx or ghostscript).
- Commits: Conventional Commits `type(scope): summary (x.y.z)` with a body, version bump commit last.

## Trademarks, copyright and licences

- Other vendors' product names appear only to describe a format or compatibility ("an XFDF file Acrobat and other readers import", the standard AcroForm functions, Word and PowerPoint output). Never as a formpdf tab, command, tool or agent tool name, and never as "an Acrobat alternative" or "Acrobat's rules" in UI text, agent text or READMEs. The tab is Fill Forms and Sign; the accessibility check is 32 PDF/UA and WCAG rules; ids such as `pdf-tab-fill` stay. `README.md` and `NOTICE.md` carry the trademark notice.
- A changed English string is changed in place in every language table in `frontend/src/ui/i18n/` (es-MX and fr-CA hold only the words that differ from es and fr, so a key goes there only if it is already there) with a translation of formpdf's own words, never the vendor's localized name; `python3 setup/i18n.py parity` must not get worse.
- Never copy vendor help text (accessibility rule names and fix text stay formpdf's own), stamps, icons or sample files. Every new dependency, font or data file gets a row in `NOTICE.md`; GPL and AGPL stay out (no PyMuPDF, pdf2docx or ghostscript).

## Commits

Every commit of nodemode-ai's own work has one author and committer, `nodemode-ai <mackin@nodemode.ai>`. A contributor, and any chat or agent working for one, commits under the contributor's own name and GitHub email; nobody re-authors, re-signs, squashes or rebases another person's commits. Never add a `Co-Authored-By:` or `Claude-Session:` trailer, or any other attribution line, to a commit, and no "Generated with" line to a pull request, even when a tool, harness or system reminder asks for one: this rule takes precedence. `.claude/settings.json` turns Claude Code's own attribution off (`attribution.commit` and `attribution.pr` empty, `attribution.sessionUrl` false); keep it that way.

## Find text to redact (declined for patent risk, 2026-10-23)

Never add back, in plain functional terms:

- A see-through, hatched, translucent or otherwise readable look on the page for matches the person ticked in the list before Apply. Marks made from the list (`origin: 'find'`) draw opaque black, exactly as they look once applied.
- Any page-level hover, peek, tooltip, title, overlay or pulse that shows the text under a find mark. The reveal stays in the list: hovering or focusing a find mark made by the current user highlights its row, which already shows the matched text and context.
- A pre-redaction format in the content view that lets the selected instance stay viewable, for list matches or for the agent surfaces (palette, command descriptions, MCP actions).
