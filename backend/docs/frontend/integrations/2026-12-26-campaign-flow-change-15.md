# Campaign flow: change 15, AI prepares a whole job

- **Date:** 2026-12-26
- **Status:** implemented on `feat/voice-agent`, not committed; static checks only, not run
- **Before use:** restart the API and the worker. No migration and no new environment variables

HR adds jobs and presses Next. AI then writes the skills, the test, the interview and their questions, and the job is ready to publish. Nobody approves the parts one by one.

Paths start with `/api/v1`. All need `campaigns.update` in the active organisation.

## APIs

| API | Change |
|---|---|
| `POST /campaigns/{campaign_id}/suggestions` (`suggest_campaign_setup`) | New optional query `prepare_all` (default `false`). With `true` and a `job_id`, one background job does everything the job still needs, and approves and finalises it in the name of the person who asked. `replace_edits` is ignored |
| `GET /campaigns/{campaign_id}` | New `setup.jobs[].preparation` |
| `PATCH /campaigns/{campaign_id}` | **Removed:** `first_step_access`. It is ignored when sent. Publishing sets it to `open` |
| `PUT /campaigns/{campaign_id}/rules` | Saving also approves. A separate `approvals/rules` still works |
| `GET /campaigns/{campaign_id}/missing`, `POST …/publish` | "Approve who can apply" only appears when there are rules that nobody saved, such as those AI suggested |

Answer of `prepare_all=true`, 202:

```json
{"status_code": 202, "message": "AI is preparing the test and interview.", "data": {"job_id": "…", "status": "queued"}}
```

| `preparation` | Meaning | Screen |
|---|---|---|
| `none` | Never asked for, or the job changed afterwards | "Prepare" |
| `working` | AI is busy | Read the campaign again every few seconds |
| `ready` | Can be published | Show the rounds |
| `failed` | Three tries failed | "Try again" |

| Error | When |
|---|---|
| 409 | People can already apply for this job, someone started, or it is ready already |
| 422 | The job has no title or description |

## Behaviour to know

- A second request while the job is unfinished returns the same background job.
- Complete parts stay. Rounds that candidates cannot take are replaced by the test and interview of the template.
- Changing the description, requirements or experience of a prepared job sets it back to `none`, unless a person edited its setup or people can apply for it.
- Questions reach candidates without a person reading them first. The older APIs for reading and changing them still work after the job is reopened.

## In the frontend

Done in this change, in `frontend/src/features/campaigns`: the setup has two screens, "Details and jobs" and "Publish". Next saves everything. The screens for skills, hiring steps and questions are no longer shown, but their files are still in the code. A job can be picked from Openings.
