# Jobs and candidates without a campaign: initial

- **Date:** 2026-12-25
- **Status:** implemented on `feat/candidate-onboard`; not merged or deployed; static checks only, not run
- **Breaking changes:** none. Run `alembic upgrade head` first (new tables `job_skill`, `resume_reading`, `application_profile`)
- **Rules:** [direct-candidates.md](../../backend/logic/direct-candidates.md)

Base path `/api/v1`, same-origin through the Next.js rewrite. Login cookies only; the organisation is the one of the session. Every answer is `{status_code, message, data}`; validation errors list `data.errors[] {field, error}`.

## Jobs

There is no permission of its own for jobs yet: reading needs `campaigns.read` or `candidates.read`, creating `campaigns.create`, changing `campaigns.update`.

| Method and path | Operation | Purpose |
|---|---|---|
| `GET /jobs?search=&status=&page=&page_size=` | `list_jobs` | Every job, from campaigns and created alone. For the job picker, use `status=active` |
| `POST /jobs` | `create_job` | 201. `title` (2 to 255), optional `description`, `department`, `employment_type`, `experience_min/max`, `openings`, `status` (`draft` or `active`, default `active`), `skills[] {name, need}` |
| `GET /jobs/{job_id}` | `get_job` | With `skills`, `campaign_count`, `can_edit_details` |
| `PATCH /jobs/{job_id}` | `update_job` | Send only what changed. `skills` replaces the list. 409 when the details are locked: a campaign uses the job, or someone applied. Status, openings and skills can always change |

`skills[].need` is `required` (counts twice in the resume match) or `preferred`. These skills are used only for people added without a campaign; a campaign keeps its own.

## Add one person (design: "Add candidate")

1. When a resume is chosen: `POST /resume-readings` (`multipart/form-data`, field `file`, PDF or DOCX up to 10 MB, `candidates.create`). Answer 202 `{reading_id, job_id, status}`. 413 too large, 415 wrong type.
2. Poll `GET /resume-readings/{reading_id}` every 2 to 3 seconds while `status` is `waiting`.
   - `ready`: fill the form from `fields` and show the "From resume" badges. `fields.skills` are `from_resume: true`. `experience_band` is ready to preselect.
   - `unreadable` or `failed`: fill by hand; the file can still be saved.
   - `is_simulated: true`: demo mode, show that the values were not read by AI.
3. Save: `POST /candidates` (`candidates.create`), 201 with the profile.

```json
{
  "job_id": "…",
  "resume_reading_id": "…",
  "linkedin_url": "https://www.linkedin.com/in/…",
  "portfolio_url": "",
  "name": "Meera Shah",
  "email": "meera@mail.example",
  "phone": "+91 …",
  "city": "Pune",
  "experience_band": "2_to_4",
  "current_role": "Backend developer",
  "current_company": "…",
  "notice_period": "30_days",
  "found_via": "referral",
  "skills": [{"name": "Python", "from_resume": true}, {"name": "Kafka", "from_resume": false}],
  "team_note": "",
  "consent": true
}
```

Required: `job_id`, `resume_reading_id` or a link, `name`, `email`, `experience_band`, at least one skill, `consent: true`.

| Field | Values (show the label) |
|---|---|
| `experience_band` | `under_1` Less than 1 year · `1_to_2` 1 to 2 years · `2_to_4` 2 to 4 years · `5_plus` 5 years or more |
| `notice_period` ("Can start in") | `now` Right away · `15_days` · `30_days` · `60_days` · `90_days` |
| `found_via` ("How they found you") | `job_site` · `referral` · `campus` · `company_website` · `agency` (Recruitment agency) |

Errors: 409 "Already in progress for <job>" with `data.application_id` (link to that profile); 409 when the resume is still being read or already used; 422 for a missing or closed job (`body.job_id`).

**Save sends nothing.** The invite comes later from the profile (not built yet).

## Several resumes for one job (preview on one side, fields on the other)

1. Upload each file with `POST /resume-readings` and keep each `reading_id`.
2. Refresh the file list with one call: `GET /resume-readings?ids=…&ids=…` (up to 50, `candidates.create`). Answer `{items: [ReadingRead]}` in the order asked; unknown IDs are left out. Poll every 2 to 3 seconds while any is `waiting`.
3. When HR opens a file: `GET /resume-readings/{reading_id}/preview`.
   - `kind: "pdf"`: show `url` in an `<iframe>`. It opens in the browser and works for 5 minutes (`expires_at`); ask again after that. Do not store it.
   - `kind: "text"`: a DOCX, which browsers cannot show. Show `text` instead.
   - `kind: "none"`: nothing to show (DOCX without text). Show a placeholder.
   Each preview is recorded in the history.
4. HR checks the fields next to it, then `POST /candidates/bulk` with `{job_id, items: [ …same fields as one person, without job_id… ]}` (1 to 50). Answer 200 with `items[] {index, added, application_id, problem}`, `added`, `skipped`. Show `problem` on the file that was not added.

The preview also works on the one-person screen, to show the resume next to the form.

## Import a CSV or Excel file

Read the file in the browser and send rows as text: `name`, `email`, `job` (title), and optional `phone`, `city`, `experience` (years such as `3`, or a band label), `current_role`, `current_company`, `can_start_in` (`Right away`, `15`, `30`, `60`, `90`), `skills` (comma separated).

- `POST /candidates/imports/check`: saves nothing. `rows[] {row, name, email, job, job_id, ready, problems}`, `ready`, `with_problems`. Problems: `Needs name`, `Needs email`, `Needs job`, `Job not found`, `Job is closed`, `Already added`, `Same email twice`, `Could not read …`. Show Ready / Not ready.
- `POST /candidates/imports/confirm`: same body; adds the ready rows. `{added, skipped, skipped_rows}`. Nobody gets a message.

Up to 1000 rows per request.

## List, profile and edit

- `GET /candidates` (`candidates.read`): everyone, direct and from campaigns. Query: `search` (name or email), `job_id`, `campaign_id`, `type` (`NORMAL`/`CAMPAIGN`), `stage`, `include_closed`, `sort` (`newest`/`name`), `page`, `page_size`. Items: `application_id`, `candidate_id`, `name`, `email`, `type`, `source`, `job {id, name}`, `campaign {id, name} | null`, `stage`, `on_hold`, `is_closed`, `match_score`, `created_at`.
- `GET /candidates/{application_id}`: the profile, with all form fields, `has_resume`, `match_status`, `added_by {id, name}`, `can_change_job`. Open the resume with `GET /applications/{application_id}/resume/link`; the match with evidence is `GET /applications/{application_id}/resume`.
- `PATCH /candidates/{application_id}` (`candidates.update`): only for `NORMAL`. Send only what changed; `skills` replaces the list; `notice_period` and `found_via` can be `null`. Changing `job_id` works only while `can_change_job` is true, and starts the resume match again. After an email change, tell HR the invite must be sent again. 409: from a campaign, job locked, or the email belongs to someone else.

Suggested status labels from `stage` and `on_hold`: `applied` Added · `test`/`interview` In progress · `selected` Shortlisted · `rejected` Rejected · `on_hold` On hold. "Invited" and "Completed" need the invite and steps, which come later.

## Not ready yet for people without a campaign

Campaign reports (`GET /applications/{id}` and the campaign board) give 404 for them; use `GET /candidates/{application_id}`. Message preview and personal link give 409 "added without a campaign". Tests and interviews come with the steps of a job.

## Verification

Static checks only: Ruff, import of the app, OpenAPI build, `alembic heads` and offline SQL of the migrations. Nothing was run against the API or the database.
