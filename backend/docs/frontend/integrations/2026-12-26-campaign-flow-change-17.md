# Campaign flow: change 17, campaigns pick jobs from Openings

- **Date:** 2026-12-26
- **Status:** implemented on `feat/complete-hiring-flow`; not merged or deployed; static checks only, not run
- **Migration and environment variables:** none for this change
- **Breaking changes:** yes. A campaign can no longer make a job, or change its details, skills, rounds or questions

A job is made and set up once, in Openings. A campaign picks jobs that are ready and gets its own copy of their setup. People can also be added to the job directly, see [direct candidates change 02](2026-12-26-direct-candidates-change-02.md).

## `/openings/new`

| Step | Endpoints |
|---|---|
| 1. Details | `POST /jobs`, `PATCH /jobs/{job_id}` |
| Open the setup | `POST /jobs/{job_id}/setup`: returns the same as `GET /campaigns/{id}`. Use its `id` as `campaign_id` below |
| 2. Skills | `POST /campaigns/{id}/suggestions`, `PUT /campaigns/{id}/skills`, `POST /campaigns/{id}/approvals/skills` |
| 3. Rounds | `POST /campaigns/{id}/rounds/suggestions`, `PUT /campaigns/{id}/steps`, `POST /campaigns/{id}/approvals/steps` |
| 4. Questions | `/rounds/{step_id}/...`, `/test-questions/...`, `/interview-questions/...` |
| 5. Final review | `POST` and `DELETE /campaigns/{id}/finalisation` |

Who can apply, fair-play checks, reviewers and publishing stay in the campaign.

Finalising makes the job ready **and opens it for people who are added directly**, so the status of its setup becomes `published`. `DELETE .../finalisation` opens it for changes again. Once someone who was added directly joined, its skills, rounds and questions are read only for good; show this with `is_locked` of `GET /jobs/{job_id}/setup`. A round with a group discussion cannot be finalised yet.

## The pop-up in a campaign

1. `GET /jobs?is_ready=true` lists the jobs that can be picked. Leave out those that are already in the campaign.
2. `POST /campaigns/{campaign_id}/jobs/from-opening` for each chosen job, one after the other, because each answer has a new `updated_at`:

```json
{ "job_id": "...", "updated_at": "setup.updated_at of the campaign" }
```

`201` with `data`: `{ "job_id": "...", "campaign": { } }`, the whole campaign.

| Status | When |
|---|---|
| 404 | The campaign or job does not exist in this organisation |
| 409 | Someone else saved first, the campaign is closed, or the job is closed, not ready or already there. Show `message` |
| 422 | Validation failed, or the campaign already has 20 jobs |

The approvals are copied too, so nothing is reviewed twice. While nobody chose who can apply, that is filled in from the job. HR approves it by saving it. It also works in a published campaign: people can apply for the job at once.

## Later changes of the job

| Changed in the job | In its campaigns |
|---|---|
| Title, description and other details | Visible at once |
| Skills, rounds, questions | Nothing. In a draft, `setup.jobs[].can_update_from_opening` becomes true: offer `POST /campaigns/{campaign_id}/jobs/{job_id}/sync` with `{ "updated_at": "..." }`. It replaces the copy and returns the campaign. 409 when the campaign is not a draft |
| Closed | Campaigns that have it go on. No campaign can pick it any more |

## Changed

| Where | Change |
|---|---|
| `GET /jobs` | New `is_ready` on each item, and the filter `is_ready` |
| `GET /jobs/{id}` | New `is_ready`, `setup_campaign_id` and `finalised_at` |
| `PATCH /jobs/{id}` | The details can change while a campaign uses the job, until the first application or invite in any campaign. The same rule as `can_edit_details`. Title, status, openings and skills can always change |
| Skills of a job (`skills`) | Filled when the skills of its setup are saved. HR does not enter them twice |
| `PATCH /campaigns/{id}` with `jobs` | Only `job_id` (now required), `openings` and `status`. It removes and orders the jobs. Other fields are ignored. An unknown `job_id` gives 422 |
| `jobs[]` of a campaign | `can_edit` and `can_edit_title` are gone: always read only |
| Skills, rounds, questions, `approvals/skills`, `approvals/steps`, `finalisation` of a normal campaign | 409, "Skills, rounds and questions change in Openings..." |

## AI prepares the whole job

This replaces parts of [change 15](2026-12-26-campaign-flow-change-15.md).

| Part of change 15 | Now |
|---|---|
| `POST /campaigns/{id}/suggestions?prepare_all=true` | Only with the `id` of `POST /jobs/{job_id}/setup`. In a normal campaign it gives 409 |
| Finalises the job | No. HR does the final review with `POST /campaigns/{id}/finalisation`. The job is ready after that |
| `preparation` = `ready` | Everything is prepared. Show "Final review" while `finalised_at` is null |
| `replace_edits` is ignored | 409 with `data.needs_confirmation` when AI would replace a round that a person changed. Ask, then send `replace_edits=true` |
| New job details reset the preparation | No. The setup stays, and HR changes it in Openings |
| `first_step_access` is removed | It stays: HR chooses `open` or `approval` in the campaign |
| Saving who can apply also approves it | The same |

The campaign page must no longer send `prepare_all`. Move this button to `/openings/new`.

## Older data

- A job that was made in a campaign has no setup of its own yet. It must be set up in Openings before a campaign can pick it.
- Published campaigns go on with the setup they have.
- A draft whose jobs were prepared in the campaign: a finalised job can still be published. Otherwise `GET /campaigns/{id}/missing` says "Finish the setup of this job in Openings, then update it here". After that, `sync` works.

## To do in the frontend

- Move the setup steps 1 to 5 to `/openings/new`, with `POST /jobs/{job_id}/setup`.
- Replace adding and editing jobs in a campaign with the pop-up, and show their details, skills and rounds read only.
- Add "Update from opening" where `can_update_from_opening` is true.
