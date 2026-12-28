# Branching model

FormPDF is built by its owner and coding agents, with one protected mainline and short-lived work branches. Everything lands through a pull request merged with a merge commit.

## The branches

```
main ──●──────────●──────────●──── release branch, always releasable; formcompiler tags v*.*.* here
        \        / \        /
         feat/... ·  fix/...        work branches, short-lived, deleted after merge

compile_vX.Y.Z  created or moved to main's head by formai-build only; formcompiler builds from it
```

| Branch | Role | Rules |
| --- | --- | --- |
| `main` | the release branch, releasable at every commit | changed only by pull request, with `ci.yml` green; no force pushes |
| `feat/<area>-<slug>` | new capability | from `main`, pull request back to `main` |
| `fix/<area>-<slug>` | a bug fix | from `main`, pull request back to `main` |
| `docs/<slug>` | README, wiki, BUILD_NOTES only | from `main`, pull request back to `main` |
| `chore/<slug>` | tooling, scripts, dependencies, CI | from `main`, pull request back to `main` |
| `compile_vX.Y.Z` | a release cut | made only by `formai-build`; never pushed or created by hand |

Areas: `frontend`, `backend`, `pdf`, `shell`, `android`, `agents`, `setup`, `docs`.

## Workflow

1. `git switch main && git pull`, then `git switch -c fix/<area>-<slug>`.
2. Commit in small steps, in the form `type(scope): summary (x.y.z)` with a body. No emoji, no attribution lines. nodemode-ai's own work is committed as `nodemode-ai <mackin@nodemode.ai>`. A contributor, and any chat or agent working for one, commits under the contributor's own name and GitHub email; nobody re-authors, re-signs, squashes or rebases another person's commits.
3. Update the `HASHOUT_LOG.md` beside the code and, when a contract changes, its page in `.docs/wiki/`.
4. For nodemode-ai's own work, the owner's `fpush` signs the commits, pushes and opens the pull request into `main`. A contributor opens theirs from their fork.
5. Merge with a merge commit once CI is green. Never squash and never rebase-merge. Delete the branch.

## Releases and tags

Versions are semantic and written with dots: `0.73.1` in files, `v0.73.1` as a tag. The last commit of a release series is `chore(release): X.Y.Z (X.Y.Z)`, bumping every version site at once. After it merges, the owner runs `formai-build`, which creates or moves `compile_vX.Y.Z` to main's head and starts formcompiler's release. formcompiler drafts the release on this repository with the tag `vX.Y.Z` at the gated commit; tags live on `main` only and are never set by hand. The wiki's Releasing page has the details.

## The wiki

`.docs/wiki/` is the wiki's source. `.github/workflows/wiki.yml` publishes it when it changes on `main`; the GitHub wiki needs one page created by hand once before the first publish. Never edit the wiki in GitHub's own editor.

## GitHub settings

- Default branch `main`. Protect it: require a pull request and the `ci.yml` checks, block force pushes and deletion.
- Protect `compile_v*`: block force pushes and deletion.
- Allow merge commits; turn off squash and rebase merging.
