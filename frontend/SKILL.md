---
name: "git-branching-workflow"
description: "Use for any git work in frontend or backend code: creating or naming branches, commits, pull requests, merges, releases, hotfixes and conflicts."
---

# Git Branching Workflow (Frontend and Backend)

The same rules apply to frontend and backend, whether they share one repository or live in two. If the repository's own docs say something different, follow those and point out the difference.

## 1. Permanent branches

| Branch | Purpose | Receives code from |
|---|---|---|
| `main` | Production. Always deployable. | `staging`, or `hotfix/*` in an emergency |
| `staging` | QA and demo testing before release. | `dev`, or a hotfix sync from `main` |
| `dev` | Daily integration of finished work. | `feat/*`, `fix/*` and other working branches, or a hotfix sync from `staging` |

Code moves in one direction:

```
feat/* or fix/*  ->  dev  ->  staging  ->  main
```

- Never commit or push directly to `main`, `staging` or `dev`. Use a pull request (PR).
- Never skip a step, such as merging `dev` straight into `main`.
- Never force-push or delete a permanent branch.

## 2. Working branches

| Prefix | Use for | Create from | PR into |
|---|---|---|---|
| `feat/` | New feature | `dev` | `dev` |
| `fix/` | Bug or issue | `dev` | `dev` |
| `hotfix/` | Urgent production bug only | `main` | `main`, then sync back |
| `refactor/` | Restructuring with no behavior change | `dev` | `dev` |
| `chore/` | Dependencies, config, CI, tooling | `dev` | `dev` |
| `docs/` | Documentation only | `dev` | `dev` |
| `test/` | Tests only | `dev` | `dev` |

A bug found on `staging` is a normal `fix/` branch: fix it through `dev`, then promote again.

### Naming

- Lowercase kebab-case: `feat/user-login`, `fix/login-token-expiry`.
- Describe the outcome in 2 to 5 words. Avoid `feat/changes`, `fix/bug` or a person's name.
- Add the ticket ID when there is one: `feat/PROJ-123-user-login`. This is the only place for capitals.
- In a shared repository, when frontend and backend build the same feature separately, add the side: `feat/web-user-login` and `feat/api-user-login`. In separate repositories, use the same name in both.

## 3. Daily flow

Check `git status` before switching branches. If there are uncommitted changes you did not make, stop and ask.

Start:

```bash
git fetch origin
git switch dev
git pull --ff-only origin dev
git switch -c feat/user-login
```

Commit and push:

```bash
git add path/to/changed-file
git diff --staged
git commit -m "feat(auth): add login form"
git push -u origin feat/user-login
```

Bring in the latest `dev` before opening the PR:

```bash
git fetch origin
git merge origin/dev
```

After the PR is merged, delete the working branch.

## 4. Commit messages

Format: `type(scope): short description`

- Types: `feat`, `fix`, `refactor`, `chore`, `docs`, `test`, `style`, `perf`, `ci`. A hotfix commit uses `fix`.
- Scope is the module: `auth`, `users`, `dashboard`.
- Use the imperative and no full stop: `fix(auth): refresh expired token`.
- One logical change per commit. Do not commit code that fails to build.
- Mark a breaking API change with `!`: `feat(users)!: rename name to fullName`.

## 5. Pull requests

- One feature or fix per PR. Keep it small enough to review in one sitting, and split it if not.
- Title uses the commit format.
- Get at least one approval from someone other than the author, and passing checks, before merging.
- The author resolves conflicts and review comments.
- Open a draft PR for work others need to see early.

Description template:

```markdown
## What changed

## Why

## How to test

## Impact
- API changes:
- New environment variables:
- Database migrations:

## Screenshots (UI changes)
```

### Merge method

| PR | Method | Reason |
|---|---|---|
| Working branch into `dev` | Squash and merge | One clean commit per feature, easy to revert |
| `dev` into `staging`, `staging` into `main` | Merge commit | Keeps shared history, avoids repeated conflicts |
| `hotfix/*` into `main`, and sync PRs | Merge commit | The fix is recognised when synced back |

Never squash or rebase between permanent branches.

## 6. Release

1. Open a PR from `dev` into `staging`. Merge when checks pass.
2. QA tests on staging. Problems go through `fix/*` into `dev`, then promote again.
3. Open a PR from `staging` into `main` after QA sign-off.
4. Tag the release on `main`, for example `v1.2.0`, and run a quick smoke test in production.

Versions: major for breaking changes, minor for features, patch for fixes.

## 7. Hotfix

Only for a production problem that cannot wait for the normal flow.

1. Update `main` and create `hotfix/payment-crash` from it.
2. Make the smallest possible fix and open a PR into `main`.
3. After release, sync back with PRs: `main` into `staging`, then `staging` into `dev`. Without this, the next release can bring the bug back.

## 8. Conflicts and rollback

- Read both sides of a conflict. Never accept all of "ours" or "theirs" without checking.
- For lock file conflicts, resolve the manifest first, then regenerate the lock file with the package manager.
- Run the checks again after resolving. If the correct result is unclear, ask the author of the other change.
- Undo merged work with `git revert` on a new branch and a PR. Never rewrite shared history.
- Do not run `git reset --hard`, `git clean -fd` or a force-push without the user's approval.

## 9. Frontend rules

- Before a PR, run lint, type check, tests and production build, using the scripts in `package.json`.
- Add screenshots for UI changes, including mobile and the loading, empty and error states.
- Put changes to shared components in their own PR when other modules use them.
- Never put secrets in client-exposed variables such as `NEXT_PUBLIC_*`.

## 10. Backend rules

- Before a PR, run lint, tests and build, using the project's own commands.
- Commit each migration with the code that needs it. Never edit a migration already merged into `dev`; add a new one.
- Pull the latest `dev` before generating a migration, to avoid conflicting versions.
- Update the API docs or schema in the same PR as an endpoint change.
- Avoid breaking the frontend: add the new field or endpoint, move the frontend over, then remove the old one.

## 11. Work across both sides

1. Agree on the API contract first: endpoint, request, response and errors.
2. Backend merges first. Frontend can use mock data until then.
3. Link the two PRs to each other.
4. Promote both sides together and test the full flow on staging.

## 12. Shared safety rules

- Never commit `.env` files, keys, tokens or passwords. Commit `.env.example` with names only.
- If a secret is pushed, rotate it immediately. Deleting the commit is not enough.
- Use separate environment variables and databases for dev, staging and production.
- Do not commit `node_modules`, virtual environments, build output or log files.
- Use one package manager per app and commit its lock file.
- Keep working branches short, ideally under two days. Merge `dev` in daily.
- If `dev` is broken, fixing it comes before new work.

## 13. Instructions for Claude

- Check the current branch before editing. If it is `main`, `staging` or `dev`, create the correct working branch first.
- Pick the prefix from the task: new behavior is `feat/`, broken behavior is `fix/`. State the branch name chosen.
- Commit, push or open a PR only when the user has asked for it. Never merge into a permanent branch without explicit approval.
- Stage specific files and review the staged diff for secrets and unrelated changes.
- Report checks honestly. If one failed or was not run, say so in the PR.
- When agents work in parallel, give each its own branch and worktree, and avoid two agents editing the same files:

```bash
git fetch origin
git worktree add ../app-user-login -b feat/user-login origin/dev
```

## 14. One-time repository setup

If `staging` or `dev` is missing, offer to create `staging` from `main`, then `dev` from `staging`. Recommend these settings to a repository admin:

- Protect `main`, `staging` and `dev`: require a PR, one approval and passing checks; block force-pushes and deletion.
- Make `dev` the default branch so new PRs target it.
- Allow squash merging and merge commits.
- Before enabling automatic deletion of merged branches, confirm the three permanent branches are protected, so a release PR cannot delete `dev` or `staging`.

## Quick checklist before merging

- [ ] Correct prefix, base branch and target branch
- [ ] Latest `dev` merged in, no conflicts
- [ ] Lint, tests and build pass
- [ ] No secrets or unrelated files
- [ ] API docs, `.env.example` and migrations updated if needed
- [ ] Reviewed and approved