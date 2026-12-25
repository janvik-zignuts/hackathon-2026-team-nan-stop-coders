# Project instructions

These rules apply to every task in this repository, even when the developer does not mention them. Several developers use AI agents here at the same time, so stay inside your own task. If two rules seem to conflict, this file wins.

## Testing: do not run or write tests

Automated testing happens only when the developer explicitly asks for it. A request to build, fix or finish something is not a request for tests.

- Do not run `pytest`, unit, integration, end-to-end or automated API tests, and do not trigger a test suite after a change.
- Do not write test cases.
- Do not start the application or send API requests just to test, without explicit permission. Building the live docs or an OpenAPI snapshot only imports the code, so it is allowed.
- Check work by reading the code and running static checks, such as linting and searching, which do not execute the application.
- Never claim that tests passed, or that something was verified by running it, unless that happened.

## Skills to load

Before creating, changing or reviewing any FastAPI code, load the first two skills and follow them, even for small edits.

- `fastapi-project-structure`: where each file goes
- `fastapi-code-practices`: how the code is written, including Verviq's rules for data, permissions, responses, errors, integrations and background jobs

Also load the third when a change affects the API or its frontend integration: endpoints, schemas, validation, errors, authentication, permissions, frontend API calls or external providers. This includes frontend-only integration work.

- `verviq-api-integration-docs`: integration notes and OpenAPI descriptions, updated in the same change as the code

Also load the fourth when a change touches an API, a schema, a model or a migration:

- `verviq-live-docs`: the team's one shared API and database artifact, linked in `docs/live-docs.json`

On a feature branch, prepare its content but never publish it. It is updated only from `develop`, after the merge. Never create another documentation artifact.

If your tool cannot load skills, read the files directly: `.agents/skills/<skill-name>/SKILL.md`.

## Working on code

- Inspect the existing implementation first. Never assume that a column, endpoint, model or helper exists: find it in the code.
- Reuse existing APIs, services and helpers before writing new ones.
- Change only what the task needs. Do not touch unrelated modules, refactor without need, or change business logic without an explicit requirement.
- Do not leave placeholders, incomplete functions or fake API responses. Do not add mock functionality unless asked. If something is blocked, say so.
- Never bypass authentication, permissions or validation to finish faster.
- Prefer the simplest implementation that is maintainable.

## Git and parallel work

- Do not commit, push, merge or rebase without permission.
- Never run destructive Git commands, such as `reset --hard`, `clean -f`, `checkout -- <file>`, `restore`, `stash drop` or a force push.
- Check `git status` before editing. Preserve uncommitted changes, and never overwrite another developer's work.
- Get approval before changing common response structures, authentication helpers or database configuration.
- Before changing a shared model or dependency, find everything that uses it.
- Report possible conflicts with other modules.

## Database safety

- Never reset, truncate or drop a database, or run a destructive migration, without explicit permission.
- Never insert dummy data into the actual database.

## Hackathon mode

- Put working features ahead of architectural complexity and early optimisation.
- Do not add infrastructure, such as Redis or Celery, or packages that are not needed now.
- Keep the code suitable for later production improvement.
- Never trade away data integrity, security or organisation-level access control for speed.

## Report after each task

Run the static checks in the skills you loaded and fix problems your change introduced. Then give a concise summary with these points, writing "None" where nothing applies:

- Implemented functionality
- Files created and modified
- APIs added or modified
- Database schema changes
- Migration commands to run
- New environment variables
- Frontend integration changes, and whether the live docs artifact needs an update after the merge
- Pending dependencies, known limitations and possible conflicts
- Testing status: Not executed as per development instructions.

Change the last line only if the developer asked for tests and they actually ran.

## Project structure

- Layout: domain-based, for every module
- Reference module: `src/auth`
- New code goes in the matching role file; endpoints live only in routers.
- Approved exceptions: none
