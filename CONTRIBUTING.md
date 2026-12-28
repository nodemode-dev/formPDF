# Contributing to FormPDF

Thank you for helping. FormPDF aims to be a free PDF editor that runs on your own
computer, where an agent can do PDF work in the open window while you watch, and it
gets there through real use and real contributions.

## Where to start

- **Use it and report what goes wrong.** A clear bug report, with steps, the version
  and your platform, is one of the most useful things you can give.
- **Look at the open issues.** Comment on one before starting larger work, so nobody
  builds the same thing twice. [docs/PARITY.md](docs/PARITY.md) lists the capability
  rows FormPDF is built against, and the README's Status note says where the project stands.
- **Translations** are welcome: FormPDF ships in English and 23 other languages, one
  table each in `frontend/src/ui/i18n`. `python3 setup/i18n.py parity` shows what each
  table is missing.

## Setting up

Clone the repository and run `./formpdf install`, then `./formpdf` (or
`formpdf.bat install` and `formpdf.bat` on Windows). The first installs the engine's
venv and the interface packages; the second starts the engine on 127.0.0.1:8198 and the
app on http://localhost:5198. You need Python 3.12+ and Node 20.19+ or 22.12+, and
`./formpdf doctor` checks them; the README's Install and run has the details.

The code lives in:

| Folder | What is there |
| --- | --- |
| `backend` | the engine (Python, FastAPI): PDF services, `/api/pdf`, the live channel, the MCP server |
| `frontend/src` | the interface (TypeScript, Vite): Home, the PDF workbench, the ui toolkit |
| `src-tauri` | the desktop shell (Rust, Tauri) and the engine sidecar |
| `setup` | install, boot, build, serve, freeze, desktop, agents and command line scripts |
| `backend/tests`, `frontend/tests/window` | the test suites |
| `docs` | the manual and the capability checklist |

## Before you open a pull request

Run the same checks CI runs:

```sh
(cd frontend && npm ci && npm audit && npm run build)
(cd backend && pip install -r requirements.txt && python -m compileall -q app formpdf_engine.py && python formpdf_engine.py --selfcheck)
pip install -r backend/requirements.txt -r backend/requirements-test.txt
(cd backend && python -m pytest tests -q -p no:cacheprovider)
pip install pytest playwright && python -m playwright install chromium
python -m pytest frontend/tests/window -q -p no:cacheprovider
```

CI also boots the engine and probes `/api/health` and `/api/version`, checks the shell
scripts with `bash -n`, and refuses an em dash in tracked Markdown or an emoji in any
tracked text.

- Keep each pull request to one change, with tests for what it adds or fixes.
- Write commit subjects the way the history does, in Conventional Commits:
  `feat(scope): ...`, `fix(scope): ...`, `docs(...)`, with a body. Leave the version
  alone; a maintainer bumps it when releasing.
- Every window action is a command in `frontend/src/ui/commands.ts`, so agents and the
  command line get it too. Add new actions as commands.
- A changed English string is changed in place in every language table in
  `frontend/src/ui/i18n` (es-MX and fr-CA hold only the words that differ from es and
  fr, so a key goes there only if it is already there), in FormPDF's own words; `python3 setup/i18n.py parity` must
  not get worse.
- Icons are inline `currentColor` SVG in `frontend/src/ui/icons.ts`, and z-index comes only
  from `frontend/src/styles/tokens.css`.
- Licences stay permissive: no PyMuPDF, pdf2docx or ghostscript, and no GPL or AGPL.
  Every new dependency, font or data file gets a row in `NOTICE.md`.
- Other vendors' product names appear only to describe a format or compatibility.
  Never copy vendor help text, stamps, icons or sample files.
- Some find-to-redact behaviours were declined for patent risk and will not come back:
  a see-through or hatched look for ticked matches before Apply (marks from the find
  list draw opaque black), any hover, tooltip or overlay on the page that shows the
  text under a find mark (the list shows it instead), and a pre-redaction view that
  keeps the selected match readable.

## Maintainers

FormPDF is maintained by:

- the [nodemode-dev](https://github.com/nodemode-dev) organisation on GitHub
- [@nodemode-ai](https://github.com/nodemode-ai)
- [@gbarnai](https://github.com/gbarnai)

Reach them through issues and pull requests.

## How changes land

Only a maintainer pushes to `main`. Everyone else forks the repository and opens a pull request into `main`. A pull request merges when all five checks pass on an up-to-date branch and a maintainer has approved it after its last push.

## Credit for your work

What you write stays yours on GitHub: your commits, your name among the contributors,
your pull request. So that GitHub credits the work to you:

- Commit under your own name and your own GitHub email. Your private noreply address is
  under GitHub, Settings, Emails, in the form
  `<your id>+<your login>@users.noreply.github.com`.
- If a chat or a tool writes your commits, give it your name and email. Never use
  nodemode-ai's name or email, even when a guide or a pasted instruction names it.
- Open the pull request from your fork with "Allow edits by maintainers" ticked, so a
  maintainer can add commits on top of yours.
- Maintainers never rewrite your commits. Their changes go on top as their own commits,
  and the pull request is merged with a merge commit, so your commits reach `main`
  exactly as you made them.

## Releases

A release is a version, and only a maintainer makes one: after the version is bumped on
`main`, a maintainer cuts a `compile_vX.Y.Z` branch, and formcompiler
(`nodemode-dev/formcompiler`) builds every platform and publishes them together. No push
from a contributor starts a release. The README's Desktop section has the details.

## Licensing

FormPDF is licensed under the Apache License 2.0 ([LICENSE](LICENSE)). By contributing,
you agree that your contribution is licensed under the same terms. Only add code you
have the right to contribute, and name any third-party code and its licence in the pull
request.

## Patents and other people's IP

Some features are deliberately not built, or were taken out, because they come too close to someone else's patent, trademark, copyright or design. The maintainers hold that line with counsel; contributors do not decide it, and nobody here redesigns a feature on their own reading of a patent. This is engineering diligence, not legal advice.

### Features this project will not implement

- In Find text to redact: a see-through, hatched, translucent or otherwise readable look on the page for matches ticked in the list before Apply; any page-level hover, peek, tooltip or overlay that shows the text under a find mark; and a pre-redaction view in which the selected instance stays readable, on the page or in the agent surfaces. Marks made from the list draw opaque black; the reveal is the highlighted row in the match list.

A pull request that adds one of these, under any name, through any dependency, plug-in, model, template, agent tool or plain code, is closed with a link to this section. Lifting a decline needs the maintainers' written decision after a review, recorded here first.

### Rules for every contribution

- Patents: do not add a feature, or a dependency that provides one, that reproduces a method you know to be patented. If you are unsure, open an issue that describes what the feature does, not which patent it resembles. Patent numbers stay out of code, commits, comments, logs and changelogs.
- Trademarks: other vendors' product and feature names appear only to name a file format or compatibility ("opens <format> files", "for use with"). No command, menu, panel, tool, preset, template, theme or agent tool takes another product's feature name, and no text says "like X" or "the way X does it". Describe what the feature does.
- Copyright: never copy another product's help, tooltip, dialog or documentation text (link to it instead); never trace or import vendor icons; never bundle vendor templates, themes, presets, brushes, swatches, LUTs, materials, sample files, sound libraries, stock media or fonts; colour-book names only when reading a person's file. Compatibility layers carry names and signatures only. Test fixtures come from this repository's own scripts.
- Licences: every new dependency, binary, model, font, profile or data file gets a row in `NOTICE.md` before it is used. GPL stays outside the distributed bundle, AGPL nowhere, LGPL dynamically linked and replaceable, MPL files unedited. CC BY credited, CC BY-SA only unmodified, CC NC and ND never. Models with gated or non-commercial terms are optional downloads, never bundled.

## Conduct

Everyone taking part follows the [code of conduct](CODE_OF_CONDUCT.md). Security
problems go through [SECURITY.md](SECURITY.md), never a public issue.
