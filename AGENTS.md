# Repository guidance

## Git workflow

- Make every change on its own branch, created from a freshly fetched
  `origin/main`: `git fetch origin && git switch -c <branch> origin/main`.
  Never commit to or push `main` directly.
- When a change is ready, always commit it, push the branch, and open a pull request
  against `main` without waiting to be asked. Further work for an open pull request
  goes on the same branch.
- Merge a pull request only when the user asks. Use a merge commit unless the user names
  squash or rebase. First bring the branch up to date (see below) and confirm the local checks
  and the GitHub version check pass.
- GitHub CI runs only the version check. Before every commit, run the lint, type, license, and
  full test checks locally on the user's Mac, including the native tests; see
  [Checks](docs/development.md#checks). Note the result in the pull request description.
- After pushing, verify the exact commit's version check on the pull request.

## Application versioning

- `sudoku/version.py` is the only application version source; package metadata, the app bundle, and About Sudoku read it.
  Never edit the version by hand; keep platform build identifiers separate.
- Install the clone-local hooks before the first commit:
  `.venv/bin/python scripts/versioning.py install` (any Python 3.11+ works without the venv).
- Each branch and pull request is one patch increment, applied by the hook at the first
  commit. Further commits to the same branch do not increment again.
- When a change is more than a fix, such as a new user-visible capability or a notable
  behavior change, recommend a minor increment to the user in your reply and the pull
  request description. Apply it only after they agree: run
  `.venv/bin/python scripts/versioning.py kind minor`, then commit the staged version.
- Change the major version only on the user's explicit request, using
  `git -c appVersioning.manual=true commit`.
- If `main` moved ahead of an open pull request, run `git fetch origin`,
  `git merge origin/main`, then `git commit --no-edit` if the hook staged a new
  version, and push. Do not use GitHub's "Update branch" button.
- See [development.md](docs/development.md#automatic-versioning) for details.

## Delivery

- Preserve the user's GitHub noreply identity in all public commits.
- Repository secret-scanning alerts and Dependabot alerts are enabled. Keep repository push
  protection disabled unless the user explicitly changes that preference.
- Publish source only. A built-app release requires separate user authorization and resolution
  of the binary provenance work described in `docs/licensing.md`.
