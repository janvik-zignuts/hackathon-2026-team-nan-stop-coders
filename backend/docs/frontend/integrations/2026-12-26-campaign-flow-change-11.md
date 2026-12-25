# Campaign flow: change 11, roleplay and external rounds removed

- **Date:** 2026-12-26
- **Status:** implemented on `feat/run-all-rounds`; not merged or deployed; static checks only, not run
- **Changes:** [change 04](2026-12-25-campaign-flow-change-04.md), [change 05](2026-12-25-campaign-flow-change-05.md) and [change 07](2026-12-26-campaign-flow-change-07.md)
- **Before use:** `alembic upgrade head`, then restart the API and the worker
- **Environment variables:** none new

A round is now a `test`, an `interview` or a `work_task`. Paths start with `/api/v1`.

## Before and after

| Where | Before | Now |
|---|---|---|
| `kind` of a round (`StepKind`) | Also `roleplay`, `external` | `test`, `interview`, `work_task`. Another value gives 422 |
| `proof` of a skill | Also `handle_person`, `do_physically` | `know`, `explain`, `make`. Another value gives 422 |
| `minutes` of a round | Up to 480 for `external` | 5 to 90 for every round |
| `content` of a round | Three forms | Only the form of `work_task` |
| Stages and the counts of each stage | Also `roleplay`, `external` | Both are gone |
| `GET /round-requests/{job_id}` | The closest kind, and always `external` | Only the closest kind. `reason` also says what it does not cover |

## Frontend actions

- Remove the two kinds and the two proofs from every list, form, label and filter.
- Show `reason` next to the option of a round request, so that HR sees what is not covered.
- A saved job that had one of these rounds loses it. Its shares may no longer make 100, so HR corrects them and approves the rounds again. The API already shows this as a problem of the plan.
- Saved templates lose these rounds too.

[Change 12](2026-12-26-campaign-flow-change-12.md) adds the kind `group_discussion`.
