# One-time setup

One person, the artifact's owner, does this once.

## 1. Share the artifact

Open the link in `docs/live-docs.json`, then use **Share**:

- Everyone who reads it: **Viewer**, or **Commenter** so frontend developers can ask questions on the page.
- One or two backend leads: **Editor**, so they can update it if the owner is away.

Editors need a Team or Enterprise plan. Keep the link inside the organisation.

## 2. Commit the files

Commit this skill, `docs/live-docs.json` and the `.live-docs/` line in `.gitignore`. In `docs/live-docs.json`, check:

| Key | Meaning |
|---|---|
| `artifact_url` | The one shared artifact |
| `branch` | The branch it is built from |
| `swagger_url` | Optional link shown at the top of the page |
| `app`, `base` | Import paths of the FastAPI app and the SQLAlchemy `Base` |
| `models_dir` | Folder searched for `models.py` files |
| `build_env` | Placeholder for every setting that has no default. Never real values |

## 3. Update it automatically after each merge

At https://claude.ai/code/routines, the artifact's owner (or an Editor) creates a scheduled task:

- **Repository:** the backend repository, as the first one. The Claude GitHub App must be installed on it.
- **Trigger:** GitHub event, `pull_request.closed`. Filters: base branch `develop`, and is merged.
- **Permission mode:** Auto. In Accept edits mode, a run started by GitHub stops to ask before publishing.
- **Environment setup script:** install the project's locked dependencies, for example `pip install -r requirements/base.txt`.
- **Prompt:**

  ```text
  Check out the latest origin/develop. Follow the "After the merge: update the artifact" section of the verviq-live-docs skill to update the artifact in docs/live-docs.json. Do not create a new artifact, change code, commit, push or run tests. Finish with the link, the commit and any breaking changes.
  ```

Use **Run now** once and check the page before relying on it.

Good to know:

- Runs use the owner's plan usage.
- Only merged pull requests start a run. A direct push to `develop` does not, so protect the branch.
- If GitHub sends more events than the hourly limit, some are dropped. The next run catches up, because it always builds from the latest `develop`.
- If the code is not on GitHub, a backend lead runs the update after each merge by asking: "Update the live docs artifact".
- The GitHub Action and `claude -p` cannot publish artifacts by default, so do not move this step into CI.

## 4. Tell the frontend repository

If the frontend is in its own repository, add this to its `AGENTS.md`, with the real link:

```markdown
Before calling a backend API, read its current contract in the shared reference: <artifact_url>. Treat it as the truth for `develop`. If it does not match what you need, tell the backend team instead of guessing.
```
