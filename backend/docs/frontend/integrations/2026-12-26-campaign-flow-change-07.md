# Campaign flow: change 07, every kind of round, any number of times

- **Date:** 2026-12-26
- **Status:** implemented on `feat/run-all-rounds`; not merged or deployed; static checks only, not run
- **Changes:** [change 06](2026-12-25-campaign-flow-change-06.md)
- **Before use:** run `alembic upgrade head`, and restart the API and the worker
- **Environment variables:** none are new

All paths start with `/api/v1`. Answers have the usual `status_code`, `message` and `data`. "Candidate session" is the login of the candidate portal.

## What is new

- A job can have 1 to 10 rounds, in any order, and the same kind more than once. Tell them apart by `id` and `name`, never by `kind`.
- Three kinds can be published: `test`, `interview`, `work_task`. The older `roleplay` and `external` are gone: see [change 11](2026-12-26-campaign-flow-change-11.md). For the group discussion, see [change 12](2026-12-26-campaign-flow-change-12.md).
- Everyone gets the same test questions, each person in their own order. The options are mixed too.
- Code answers are run and marked with their hidden tests: see [change 08](2026-12-26-campaign-flow-change-08.md).

## Must change in the frontend

| Where | What |
|---|---|
| Kinds (`StepKind`) and stages (`Stage`) | Add `work_task`. A missing label can break a candidate list |
| Setup of rounds | Allow several rounds of one kind in any order. The old form knows only one test and one interview |
| Next step codes of the candidate | Add the codes below. `heading`, `text` and `button` come from the API |
| Test | Show questions and options in the order of the API. Send the index in the options as shown |

New next step codes: `work_task_open`, `work_task_in_progress`.

## Changed answers

| API | Now also |
|---|---|
| Lists and `GET /applications/{application_id}` | `current_step` `{id, kind, name}`: the round they are in, or null. `stage` is only its kind |
| Steps in scores, results and the candidate's pages | `name` |
| Interview time and decisions | `step_id` |
| `GET /applications/{application_id}/answers` | For each attempt: `criteria[]`, `work`. For each test answer: `shown_number` |
| Quotes and recommendation reasons | `criterion`: the line of the scoring guide |
| Campaign analytics | `rounds[]`: every round of every job. `steps[]` still adds up each kind |
| CSV export | A second round of a kind has its own column, such as `test_2_score` |

Moving several people forward at once needs people of one job to wait for the same round.

## New for HR

| API | Permission | Errors |
|---|---|---|
| `GET /applications/{application_id}/work-files/{file_id}/link` (`get_work_file_link`) | `candidates.read` or `candidates.review` | 404 |

## New for the candidate

All need the candidate session. Start each round with the existing start API, and end it with the existing submit API. The clock of these rounds never pauses.

| API | Does |
|---|---|
| `GET /candidate/attempts/{attempt_id}/work-task` | The task, and what is saved |
| `PUT /candidate/attempts/{attempt_id}/work-task` | Saves `{text, link, language, code}`. It replaces everything written before |
| `POST /candidate/attempts/{attempt_id}/work-files` | One file as `multipart/form-data`, field `file`. 5 files, 10 MB each. 413: too large. 415: wrong type |
| `DELETE /candidate/attempts/{attempt_id}/work-files/{file_id}` | Removes a file |

Errors for all: 401 without a session, 404 for someone else's attempt, 409 when the time is over, the round is finished, or it is another kind.

- **Work task:** show only the fields in `submit_as`, and use `accepted_extensions` for the file picker.

## Known limits

- AI cannot open links or read scanned PDFs of a work task. A person marks what needs them. For Excel files and pictures, see [change 10](2026-12-26-campaign-flow-change-10.md).
- Tests that started before this change keep the old order.
