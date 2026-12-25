---
name: verviq-api-integration-docs
description: Maintain Verviq frontend and backend integration documentation and FastAPI OpenAPI contracts. Use when adding or changing an endpoint, request or response schema, authentication, permissions, frontend integration, or external provider integration.
---

# Verviq API integration documentation

## Source of truth and discovery

1. Read the repository instructions, existing `docs/`, API routes, Pydantic schemas, authentication and permission dependencies, frontend API clients, tests, migrations, and the current generated OpenAPI schema. Respect the repository's existing conventions and commands. Do not invent a deployed endpoint or claim a deployment occurred.
2. Work from the actual branch and current code. Document an implemented contract accurately; label proposed, pending, simulated, unavailable and unverified behaviour. Record an externally observable API change even if the change affects only validation, access control or errors.
3. If this is an existing repository, preserve its documentation structure; if none exists, create the proposed structure below. Update documentation in the same change as the code whenever possible. Do not commit, push, deploy or notify others unless explicitly instructed.

## Recommended repository structure

```text
docs/
  README.md                         # documentation index and ownership
  backend/
    architecture.md                 # auth, tenancy, jobs, errors, dependencies
    api-conventions.md              # pagination, errors, timezone, IDs, versions
    openapi.json                    # generated snapshot, if repository policy tracks it
    integrations/                   # outbound services, configuration and limits
    logic/                          # one page per workflow or business rule
  frontend/
    architecture.md                # routes, client, state and session handling
    api-integration-index.md        # current mapping by feature and latest notes
    integrations/
      YYYY-MM-DD-feature-initial.md
      YYYY-MM-DD-feature-change-01.md
```

Each integration's initial note explains how frontend calls the implemented backend. Once the original integration note has been committed or deployed, preserve it and create a NEW dated change note for every later contract change, even when related to the same feature. Keep a pending, uncommitted initial note current while it is being developed. Maintain the index so the frontend and future agents can find the initial note and all later change notes in chronological order. Never overwrite published history or infer deployment from a commit. Existing approved templates take precedence.

The notes also appear in the team's shared API and database artifact. Follow `verviq-live-docs` for that. It is updated from `develop` after the merge, never from a feature branch.

## Integration note content

For every initial note or subsequent change note record:

- Feature name, scope, date, status and source commit/PR or deployment version if known.
- API base path and environment placeholders. HTTP method, endpoint path, operation ID, OpenAPI tag and short purpose.
- Authentication method; how the active organisation is selected; module/action permission and object-level/assignment checks.
- Path, query, header and body fields with types, required/optional and nullable distinctions, constraints and defaults.
- Sanitised request and response examples, status codes, error shapes, pagination/filter/sort semantics and any idempotency or concurrency behaviour.
- Frontend route/component or API client, user-visible loading, empty, success, failure, retry and permission-denied states.
- Backward compatibility, breaking changes, migration steps, feature flags and rollout details if known. For change notes list before/after and frontend actions.
- Upload/content types, asynchronous job status and polling/webhook conventions where applicable. Document external integration environment variables by name only, service limitations, test mode and fallbacks.
- Verification actually performed (static review only, unless the developer asked for tests), known limitations and the precise link/path to the current generated OpenAPI operation and related docs. Never copy real secrets, candidate data or access tokens.

## FastAPI and OpenAPI

Keep FastAPI routes, Pydantic request/response models, validation and documentation consistent with actual implementation. Supply meaningful `summary`, `description`, `tags`, stable unique `operation_id`, typed parameters and security dependencies. Define accurate `response_model`, status codes, error responses and examples where useful. Use `Field` descriptions and examples and document nullable values, pagination, sort/filter values and error conditions. Include permission requirements and organisation context in operation descriptions; do not claim custom OpenAPI security metadata enforces access.

Do not manually edit generated OpenAPI snapshots. If the repository tracks a snapshot, generate it from the application using its documented command and update it with the code change. Generating a tracked snapshot is allowed, because it is a build step and not a test. Check the relevant operations, schemas and tenant/permission boundaries by reading the code. Do not run or write automated tests, start the application or send API requests to verify the documentation unless the developer explicitly asks. Never claim that a check passed when it did not run. Preserve compatibility or document the breaking change and migration.

## Organisation switching and authorisation

One user may belong to multiple organisations. Treat the chosen organisation ID as untrusted request context: authenticate the user, verify active membership, resolve role permissions in that same organisation, then verify resource ownership and any interviewer assignment on every applicable request. Do not trust a frontend role or organisation selector. Document the actual location of the organisation identifier and how switching refreshes cached data and permissions. Document permission updates, cache invalidation and audit behaviour when implemented. Do not invent an enforcement mechanism not present in code.

## Completion report

After the task, give the report defined in `AGENTS.md`. Make sure it lists the APIs added or changed, what the frontend must change, new environment variables, and provider limits or sandbox restrictions. State the testing status as "Not executed as per development instructions." unless the developer asked for tests and they ran.

## Handoff checklist

- [ ] Route, schemas, authentication and permission behaviour match the implementation.
- [ ] An initial note or a new post-commit/post-deploy change note exists.
- [ ] Frontend integration index points to every note in order.
- [ ] Swagger/OpenAPI descriptions and examples match live route definitions.
- [ ] Generated schema snapshot is refreshed if the repository tracks one.
- [ ] Frontend and backend documentation reflect applicable changes.
- [ ] The completion report is given, and testing status is stated truthfully.
- [ ] Static checks, unresolved issues and rollout status are accurately recorded.
