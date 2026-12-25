# Jobs and candidates without a campaign: change 03, a hiring setup for each job

- **Date:** 2026-12-26
- **Status:** implemented on `feat/complete-hiring-flow`; not merged or deployed; static checks only, not run
- **Changes:** [change 01](2026-12-25-direct-candidates-change-01.md), which no longer applies, and a part of [change 02](2026-12-26-direct-candidates-change-02.md)
- **Breaking changes:** yes, see "Removed"

People added without a campaign now go through all rounds of their job, like people of a campaign. Templates, duplicate jobs and campaign copies are gone.

## New endpoints

| Endpoint | Permission | Does |
|---|---|---|
| `POST /jobs/{job_id}/setup` | `campaigns.update` | Returns the setup, and makes an empty one when there is none. No body. The same answer as `GET /campaigns/{id}`. 409 when the job is closed |
| `GET /jobs/{job_id}/setup` | `campaigns.read` or `candidates.read` | Reads its state, and never makes one |

`GET` returns `data`:

```json
{
  "job_id": "…",
  "campaign_id": "…",
  "status": "draft",
  "is_ready": false,
  "is_locked": false,
  "waiting_count": 12
}
```

`campaign_id` and `status` are null when there is no setup yet. A closed setup counts as none.

## The flow

1. HR opens a job. Show "Set up hiring" when `campaign_id` is null, and send the `POST`.
2. Open the same setup screens as for a campaign with this `campaign_id` and `job_id`: skills, rounds, content, finalise. **Leave out** the campaign name, dates, apply link, QR code, who can apply, other jobs and publish.
3. `POST /campaigns/{campaign_id}/finalisation` opens the setup. There is no publish step. Campaigns can pick the job from then on, see [campaign flow change 17](2026-12-26-campaign-flow-change-17.md). The answer is 409 with `data.missing` when something is missing, also for a group discussion.
4. The people who waited join at `applied`, without an email. Someone added later joins at once.
5. HR selects people and sends `POST /campaigns/{campaign_id}/applications/bulk`, which emails them their round.

Before anyone joined, `DELETE /campaigns/{campaign_id}/finalisation` opens the setup for changes and makes it a draft again. With `is_locked` true it stays read only.

## Changed

| Where | Change |
|---|---|
| `GET /candidates`, `GET /candidates/{id}` | New `setup_campaign_id` (null for people of a campaign: use `campaign.id`), `can_move_forward` and `waits_for_setup`. `campaign` stays null for `NORMAL` |
| `has_interview` | True once the person is in any hiring process |
| `POST /candidates` | New 409 with `data.reason = "already_took_part"` and `data.application_id` |
| `POST /candidates/bulk`, `/candidates/imports/*` | The same, as a problem of the item or row |
| `PATCH /candidates/{id}` with `job_id` | Also possible after the person joined, at `applied` and before any round. The same new 409 |
| `GET /jobs/{id}` | `can_edit_details` stays true while people only wait for the setup, and while campaigns use the job |
| `PATCH /campaigns/{id}`, `POST .../publish`, `POST .../uploads` | 409 with a clear `message` when used for a hiring setup. Change the job with `PATCH /jobs/{id}` |
| `POST /campaigns` | Always blank. Send `{}`. An older `template` is ignored |
| `GET /campaigns/templates` | Deprecated, returns only `blank` |

## Removed

| Removed | Do this instead |
|---|---|
| `POST /candidates/{id}/interview` | The hiring setup of the job |
| `interview` in `POST /candidates`, and `invitation` in its answer | Move the person to the interview round, then see [voice interviews change 04](2026-12-26-voice-interview-change-04.md). `send_email` and `email_queued` stay |
| All `/templates` endpoints, `POST /campaigns/{id}/jobs/from-template`, `POST /campaigns/{id}/jobs/{job_id}/duplicate` | Make a job, and let AI suggest its skills and rounds |
| `POST /campaigns/{id}/copy` | `POST /campaigns` |
| `setup.jobs[].source_template_id`, `setup.copied_from_id` | Nothing |

## To do in the frontend

- Remove the copy button and `campaignsService.copy` (`campaignDetailSection.tsx`, `useCopyCampaign.ts`).
- Remove the choice of a template from the new campaign page, then `campaignsService.templates` and `useTemplates.ts`.
- Remove `templates` from `OPTIONAL_MODULES` when its pages are gone. The backend still accepts the module.
- Add "Set up hiring" to the job page, with `waiting_count`.
- In the candidate list, offer "Move forward" when `can_move_forward`. Send one bulk request for each `setup_campaign_id` or `campaign.id`.
- With `waits_for_setup`, show "Waiting for the hiring setup of this job" with a link to it.
