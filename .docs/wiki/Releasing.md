# Releasing

FormPDF builds nothing for release in its own repository. formcompiler (nodemode-dev/formcompiler) builds and signs every release from its registry entry for FormPDF (apps/formpdf.json in formcompiler), and a private publishing pipeline puts the published files on the download store (https://dl.formai.studio) and in the catalogue that FormPortal and https://formai.tools/download/ read. This repository's job is to land a version bump on main with CI green.

## The release flow

1. **The work.** Work branches land on main through pull requests, each merged with a merge commit, never squashed ([[Development-Workflow]], `.docs/BRANCHING.md`).
2. **The release commit.** The last commit of a series is `chore(release): X.Y.Z (X.Y.Z)`. It changes every version site at once (below) and adds the version's `CHANGELOG.md` section.
3. **The pull request.** The owner's `fpush` signs the commits, opens the pull request and merges it with a merge commit when CI passes.
4. **The build.** The owner runs `formai-build`, which creates or moves `compile_vX.Y.Z` to main's head and starts formcompiler's release. Nobody pushes a `compile_v*` branch by hand. formcompiler's watch also runs every hour.
5. **The gate and the builds.** formcompiler checks the branch name against the version in `src-tauri/tauri.conf.json`, the commit on main, a version above the highest published one, and `ci.yml` green on that commit. It builds macOS (Apple silicon and Intel), Linux x64 and Windows x64, and the experimental android extra, `setup/build_android "$FORMCOMPILER_VERSION"` (see [[Android]]). A failed experimental extra does not block the desktop release.
6. **The draft and the publish.** formcompiler drafts the release `vX.Y.Z` on this repository, tagged at the gated commit, with the installers (dmg, setup.exe, msi, the portable zip, AppImage, deb, rpm), the APK, the checksums, the form-app.json card and the skills zip. The owner reviews and publishes it; a published release is never overwritten.

formcompiler holds the Apple and Windows signing identities, the updater key and the Android release key (`FORMAI_ANDROID_*`).

## Version sites

The v0.73.1 release commit (`git show --stat 8bc4b72`) changed these, and every release changes the same set:

| File | What changes |
| --- | --- |
| `src-tauri/tauri.conf.json` | `version` (formcompiler and the Android build read it here) |
| `src-tauri/Cargo.toml`, `src-tauri/Cargo.lock` | the shell crate |
| `frontend/package.json`, `frontend/package-lock.json` | the window package (two fields in the lock) |
| `frontend/src/version.ts` | `VERSION`, which the launcher's banner and the window show |
| `backend/app/__init__.py` | the engine's version |
| `README.md` | the version badge and the status badge |
| `.claude/skills/formpdf-harness/SKILL.md`, `.claude/skills/formpdf-skillset/SKILL.md` and their mirrors in `.agents/skills` | the version the skills name |
| `CHANGELOG.md` | the version's section, `## X.Y.Z`, with New, Changed, Fixed and Known issues written for the people who use the app |

## Release notes

The release text is the version's CHANGELOG section: a one-line summary, then the headings it needs, each change in the user's words, saying what happens now and, for a fix, what happened before. No emoji or long dashes.

## Related

[[Development-Workflow]] · [[Desktop-Shell]] · [[Android]]
