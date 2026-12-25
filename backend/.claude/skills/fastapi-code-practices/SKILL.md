---
name: fastapi-code-practices
description: Verviq backend and FastAPI code rules. Use when writing, refactoring or reviewing endpoints, schemas, database models, migrations, queries, IDs, audit fields, soft deletion, organisation permissions, API responses, error handling, background workers, AI processing or third-party integrations.
---

# Verviq backend code practices

Apply these rules across all FastAPI modules, database models, background workers and API integrations. For where files go, use `fastapi-project-structure`. For integration notes and OpenAPI, use `verviq-api-integration-docs`.

## Testing

Do not run or write tests, start the application or send API requests to test, unless the developer explicitly asks. Check the work by reading it and running the static checks below, and never claim that tests passed when they did not run. Only when tests are requested, read [references/tests-example.md](references/tests-example.md).

## Workflow

1. Read the repository instructions, architecture, models, migrations and docs, plus the reference module named in `AGENTS.md`. Confirm that the columns, endpoints and helpers you plan to use exist. Check installed versions (Python 3.11+, FastAPI 0.115+, Pydantic 2.7+, SQLAlchemy 2.0+).
2. Reuse the project's shared response, error, audit and permission helpers. If they do not exist, or you are adding a new module, read [references/worked-example.md](references/worked-example.md) and follow its patterns.
3. Write the code using the rules below.
4. Run the static checks at the end, then review the diff against the review list.

If existing code breaks these rules, apply them to what you add or change, and report the rest. Ask before changing existing column types, or response shapes that clients already use.

## 1. IDs

- Generate IDs as UUIDs in the application, and store them as canonical 36-character strings in PostgreSQL `varchar(36)`.
- Do not use the native `UUID` type or auto-incremented IDs for these identifiers.
- A primary key and every foreign key that references it use the same string type and length.
- Validate and normalise IDs at API boundaries, so uppercase or unhyphenated input still matches the stored value.
- An ID alone never proves that a user may access a record.

## 2. Audit fields

Every application table has these six columns. Define them once in the common base model, and reuse the central audit and soft-delete helpers instead of setting the fields by hand in each service:

| Column | Type |
|---|---|
| `created_at`, `updated_at` | timezone-aware timestamp |
| `created_by`, `updated_by` | user ID, `varchar(36)` |
| `deleted_at` | nullable timezone-aware timestamp |
| `deleted_by` | nullable user ID, `varchar(36)` |

- Use UTC.
- **Create:** set `created_at`, `updated_at`, `created_by` and `updated_by`.
- **Update:** set `updated_at` and `updated_by`.
- **Soft delete:** set `deleted_at`, `deleted_by`, `updated_at` and `updated_by` in the same transaction.
- Take the actor from the authenticated backend context. Never accept audit fields or actor IDs from the frontend, so leave them out of input schemas.
- For a system or background action with no authenticated user, do not invent a user ID. Leave the actor field null, and record the system actor and the initiating user separately when known. The actor columns must therefore allow null wherever system actions can write.
- Bulk `update()` statements skip helpers on the model, so set the audit columns in the statement.

## 3. Soft deletion

- Use soft deletion throughout. Do not call `session.delete()` or issue `DELETE` on application tables.
- Normal list, detail, update and delete queries exclude rows where `deleted_at` is not null. This includes joined tables.
- Viewing or restoring deleted records needs explicit authorisation.
- For each new table, decide what deletion does to related records, uniqueness and restoration. Use a partial unique index (`WHERE deleted_at IS NULL`) when a value may be reused after deletion.
- Protect audit history. Audit fields do not replace an audit log.
- Permanent deletion or anonymisation needs a separately approved retention policy.

## 4. Organisations and permissions

A user can belong to several organisations. The selected organisation ID is untrusted input. On every applicable request, the backend verifies that:

1. The user is authenticated.
2. The user has an active membership in the selected organisation.
3. Their role in that organisation has the required module/action permission.
4. The requested record belongs to that organisation.
5. Any additional assignment restriction is satisfied.

- Checks 1 to 3 belong in a shared dependency. Checks 4 and 5 belong in the query itself, so another organisation's record gives the same 404 as a missing one.
- Only authorised users may change roles and permissions. Audit each change, and invalidate or refresh permission caches.
- Prevent removal of an organisation's last active owner. Lock the relevant rows, so two simultaneous removals cannot both succeed.

## 5. Sessions and transactions

- Use a request-scoped session or a context manager, so it closes on success, failure, cancellation and timeout. Closing returns the connection to the pool. Do not dispose of the shared engine after a query.
- Never share a session between concurrent requests, tasks or `asyncio.gather` branches. Workers and scheduled tasks create and close their own.
- Do not hold a transaction open while waiting for an AI provider, another external service or a long-lived WebSocket. Reading also opens a transaction, including the permission check, so commit or close the session before the call and open a new transaction afterwards.
- Commit once, when the whole unit of work succeeds. Roll back on failure.
- Commit before building the response, not after a dependency's `yield`: that code can run after the response is sent, so a failed commit would look like success.
- Use `AsyncSession` with an async driver, `expire_on_commit=False` and explicit relationship loading. Avoid a query per row.
- Filter, join and aggregate in SQL. Never build SQL with f-strings.
- Let database constraints enforce uniqueness and catch `IntegrityError`, because checking first and then inserting is a race.

### Indexes, migrations and seed data

- Index foreign keys, organisation IDs, status fields and other columns that queries often filter or sort on. PostgreSQL does not index foreign keys by itself. Prefer one combined index that matches the query, such as `(organisation_id, status)`, over several single ones.
- Change the schema only through Alembic migrations, with a downgrade. Read an autogenerated migration before keeping it: a rename appears as a drop and an add.
- Before creating a migration, get the team's latest migrations and run `alembic heads`. There must be one head. If two appear, point your own unshared migration at the other head. If both are already shared, propose a merge migration. Never edit a migration that others have applied.
- Never reset, truncate or drop a database, or run a destructive migration, without explicit permission. Report the migration command rather than running it on a shared database.
- Keep reusable seed scripts for default roles, permissions and master data. They must be idempotent: match on a natural key such as the permission name, so a second run changes nothing. Never insert dummy data into the actual database.

## 6. API responses

Every application HTTP API returns one JSON object:

```json
{"status_code": 200, "message": "Request completed successfully.", "data": {}}
```

- `status_code` matches the actual HTTP status. `message` is a clear string.
- `data` is always an object: `{}` when there is no result, and lists go inside it, as in `{"items": [...]}`.
- Do not use HTTP 204, which cannot carry a body. Use 200 with empty `data`.
- Errors use the same structure, with safe details inside `data`.
- Keep messages, status definitions and shared values in central constants. Build responses with the shared schema and helper, not by hand in each endpoint.
- Global exception handlers format authentication, permission, validation, unknown-route and unexpected errors.
- Put application APIs under one version prefix, `/api/v1`, set once in `main.py`. The health check may stay outside it.
- Use the same naming everywhere: plural nouns in paths, `snake_case` for request and response fields, unless the existing API uses something else.
- Give listing APIs pagination, plus searching, filtering and sorting where the screen needs them. Set a maximum page size, and accept only a fixed list of sort fields.
- Return only the fields the client needs, and never sensitive or internal ones.
- Keep existing frontend integrations working: add optional fields rather than renaming or removing. Ask before a breaking change.
- Reuse an existing API or service rather than creating a second one for the same data.
- If an endpoint must return something that is not JSON, such as a file download or a stream, ask the user how it should be handled. Its errors still use this format.

## 7. Error handling

Every application endpoint has one outer `try` and one `except`:

```python
@router.get("/{candidate_id}")
async def get_candidate(
    candidate_id: IdStr, ctx: CanRead, session: SessionDep
) -> ApiResponse[CandidateRead]:
    try:
        candidate = await service.get_candidate(session, ctx, candidate_id)
        return success(CandidateOutcome.FETCHED, CandidateRead.model_validate(candidate))
    except Exception as exc:
        raise_api_error(exc)
```

- The function body starts with `try`. Add another endpoint-level `try` only when a transaction needs its own rollback or recovery boundary.
- The `except` only calls the shared handler. It keeps the status of known errors and turns the rest into a safe 500. Never return a success response from it or swallow the exception.
- Services raise domain exceptions and do not import HTTP types. They may catch a specific error to translate it, such as `IntegrityError`.
- Global handlers are still required, because validation and dependency errors happen before the endpoint body starts.
- Never expose stack traces, SQL, secrets or sensitive candidate data in a response. Validation errors must leave out the submitted value.
- Log unexpected errors with a correlation ID, and return that ID in `data`. Exception text and SQL parameters can contain candidate data, so keep them out of logs.

## 8. AI processing and background jobs

- AI processing runs in a background worker by default:
  1. Verify permission, then save the job record in one transaction.
  2. Return HTTP 202 with `job_id` and `status` inside `data`.
  3. The worker opens its own session, loads its input and closes the transaction. It then calls the provider, and saves the result in a new transaction.
  4. The frontend reads progress and results from an authorised status endpoint, which applies the same organisation checks.
```json
{
  "status_code": 202,
  "message": "AI processing has started.",
  "data": {"job_id": "550e8400-e29b-41d4-a716-446655440000", "status": "queued"}
}
```

- Use the project's agreed reliable handoff. If there is none, let a worker process poll the job table with `SELECT ... FOR UPDATE SKIP LOCKED`, mark the job as running and commit, so no broker is needed. If the project does use a queue, write an outbox row in the same transaction as the job.
- Do not add Redis, Celery or other infrastructure without first explaining why the job table is not enough, and getting agreement.
- Set timeouts and bounded retries. Make jobs idempotent, because a job can run twice, for example when a worker stops halfway. Record a final failed state, so the frontend does not poll forever.
- Do not use FastAPI `BackgroundTasks` for this work: it has no retries and is lost if the process stops.
- Wait for AI inside the request only when explicitly asked, with a bounded timeout and a fallback.
- Keep provider credentials on the backend.

### Third-party services

- Give each AI provider, Twilio, email and other external service its own module, with a `client.py`. Services and workers call it; routers never do.
- Reuse the existing clients and their configuration.
- Never send real WhatsApp messages or emails, or make paid AI requests, to check your work without explicit permission.
- Prevent duplicate requests and unnecessary cost: save a result and reuse it, use the provider's idempotency key where it has one, and do not retry errors that cannot succeed.
- Document provider limits, sandbox restrictions and required environment variables.

### Human review

- AI scores and proctoring flags support human review. They must never make a hiring decision automatically, so do not write code that changes a candidate's outcome from a score alone.

## 9. Documentation

When an API changes, follow `verviq-api-integration-docs` in the same change. Document the full response, including the `status_code`, `message` and `data` wrapper, and its error responses. Never claim a commit, deployment or test that did not happen.

## 10. General FastAPI and Python

**Endpoints**
- Declare parameters and dependencies with `Annotated`, and a return type on every endpoint.
- Set `prefix`, `tags` and shared dependencies on the `APIRouter`. Give each operation a stable `operation_id` and a `summary`.
- Keep endpoints thin: call a service and wrap the result.

**`async def` or `def`**: one blocking call in `async def` stalls every request on that worker.

| The function does | Write |
|---|---|
| Awaits async libraries | `async def` |
| Calls a blocking library, or you are unsure | `def` (runs in a thread pool) |
| Both | `async def`, with `await run_in_threadpool(blocking_fn, arg)` |
| Heavy CPU work | a background worker |

Reuse one `httpx.AsyncClient`, created in the app's lifespan, and always set timeouts.

**Pydantic v2**
- Use separate schemas for input and output. Never return an ORM object without a public schema.
- Put constraints on fields. For PATCH, use `model_dump(exclude_unset=True)`, and reject an explicit `null` for columns that cannot be null.
- Use v2 names: `model_dump`, `model_validate`, `ConfigDict`, `field_validator`.

**Settings and security**
- Read configuration through `pydantic-settings`. Give required values no default, so a missing one stops startup, and type secrets as `SecretStr`.
- Never hardcode keys, credentials, URLs or environment-specific values. Never commit `.env`.
- Add every new variable name to `.env.example` in the same change, without a real value.
- Provide a health-check endpoint that covers the application and the database connection. It must not reveal connection details.
- Use the project's one dependency tool, and lock versions. Do not add a package when the existing ones can do the job.
- Use PyJWT with an explicit `algorithms=[...]` list and an expiry. Hash passwords with Argon2 or bcrypt.
- List allowed CORS origins. Do not combine `*` with credentials.
- Use `logging`, not `print`. Never log tokens, passwords or request bodies.

## Static checks

These read the code without running it. Run Ruff on the files you changed, and do not reformat other developers' files.

```bash
ruff check --extend-select FAST,ASYNC,B,I,UP --ignore FAST003,BLE001 <changed files>
ruff format --check <changed files>
# Each hit below needs a reason
grep -rnE 'HTTP_204|status_code=204|session\.delete\(|autoincrement|Uuid\(|\bUUID\(as_uuid|gen_random_uuid' src --include='*.py'
```

`FAST003` is off because it wrongly reports path parameters used inside an aliased dependency. `BLE001` is off because it rejects the outer `except Exception` that every endpoint needs. `ASYNC` does not find every blocking SDK or database call. Run the project's type checker too, if it has one.

## Review list

- [ ] New tables have `varchar(36)` IDs, all six audit columns and a migration
- [ ] Every query filters by organisation and excludes soft-deleted rows, including joins
- [ ] Every protected endpoint checks login, active membership and permission
- [ ] Every endpoint has one outer `try`/`except` and returns the shared response
- [ ] Body `status_code` matches the HTTP status, and `data` is an object, for errors too
- [ ] No transaction stays open during an AI or external call
- [ ] No audit field or actor ID comes from the client
- [ ] No sensitive data in responses or logs
- [ ] No blocking call inside `async def`, and no query runs once per row
- [ ] Every column, helper and endpoint the code uses really exists
- [ ] Filtered columns are indexed, and there is one Alembic head
- [ ] No provider call in a router, and no real message or paid request was sent
- [ ] No placeholder, mock or hardcoded configuration remains
- [ ] `.env.example` and the API docs are updated
- [ ] The final report says tests were not executed

## Sources

- Verviq backend development practices (sections 1 to 9). These take priority over the general advice in section 10.
- FastAPI's official agent guidance, bundled in recent `fastapi` releases under `.agents/skills/fastapi`
- https://github.com/zhanymkanov/fastapi-best-practices
- https://mcpmarket.com/tools/skills/fastapi-best-practices-3
