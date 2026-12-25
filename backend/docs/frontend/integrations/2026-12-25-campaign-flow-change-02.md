# Campaign flow: change 02, separate setup for each job

- **Date:** 2026-12-25
- **Status:** implemented on `feat/api-campaign-flow`; not deployed yet; static checks only, not run
- **Changes:** [change 01](2026-12-25-campaign-flow-change-01.md)
- **Breaking changes:** yes, see below. Run `alembic upgrade head` first.
- **New endpoints:** none

Each job of a campaign now has its own skills, steps, questions and approvals. Who can apply, dates, monitoring and reviewers stay the same for the whole campaign.

## Breaking changes

| Before | Now |
|---|---|
| `steps` in the campaign | `jobs[].steps` |
| `setup.skills` | `setup.jobs[].skills` |
| `setup.approvals` | `setup.jobs[].approvals` for `skills` and `steps`; `setup.rules_approval` for who can apply |
| `setup.is_locked`, `setup.suggestions_simulated`, `setup.suggestion_job` | The same fields in `setup.jobs[]` |
| `details.steps`, `details.has_interview`, `details.data_notice` on the apply page | The same fields in `details.jobs[]`. Show those of the chosen job |
| Missing items had `step` and `text` | They also have `job_id`, null when the item is about the campaign. `text` starts with the job title |
| `GET /campaigns/{campaign_id}/questions` returned all questions | It returns the questions of one job, with its `job_id` |

Match `setup.jobs[]` with `jobs[]` by `job_id`.

## Send `job_id` in the query

It can be left out when the campaign has exactly one job, active or not. Otherwise a missing or unknown one gives 422 for `query.job_id`.

| API | Note |
|---|---|
| `POST /campaigns/{campaign_id}/suggestions` | Prepares one job |
| `PUT /campaigns/{campaign_id}/skills` and `/steps` | The full list of one job |
| `POST` and `DELETE /campaigns/{campaign_id}/approvals/{part}` | Ignored for `rules` |
| `GET /campaigns/{campaign_id}/notice` | |
| `GET /campaigns/{campaign_id}/questions` | |
| `PUT /campaigns/{campaign_id}/test-questions/order` | |
| `POST /campaigns/{campaign_id}/test-questions/from-saved` and `/approve-all` | |

Adding a question needs no `job_id`: the question belongs to the job of its `skill_id`. A question can only move to another skill of the same job.

## Rules

- A new job starts with the steps of the campaign's template. Removing a job removes its setup.
- Copying a campaign copies the setup of each job.
- Publishing checks every active job. Inactive jobs are not checked.
- To add a job to a published campaign: save it as `inactive`, prepare and approve its setup, then save it as `active`. Making it `active` too early gives 409 with the missing items.
- The lock is for each job. When someone starts a step for one job, the setup of the other jobs can still change.
- AI suggestions work in a draft, or for an inactive job that nobody applied for. Otherwise the answer is 409. They fill in who can apply only in a draft, when that is empty or the campaign has one job.
- A bulk move to the next step can include people of different jobs when their next step is of the same kind.
- The CSV export has one column for each kind of step and one for each skill name, for all jobs together.

## Existing campaigns

The migration gives the current setup to the first job and copies it to the others. It stops, without changing anything, when someone already took a step for another job.
