# Campaign flow: change 05, templates, interviewers, resume questions and AI recommendation

- **Date:** 2026-12-25
- **Status:** implemented on `feat/voice-interview-rounds`; not merged or deployed; static checks only, not run
- **Changes:** [change 04](2026-12-25-campaign-flow-change-04.md)
- **Before use:** run `alembic upgrade head`, and restart the API and the worker.
- **Rules:** [templates.md](../../backend/logic/templates.md), [round-pipeline.md](../../backend/logic/round-pipeline.md), [campaign-flow.md](../../backend/logic/campaign-flow.md), [voice-interviews.md](../../backend/logic/voice-interviews.md)

Every answer has the usual `{status_code, message, data}`. Errors: 401 not logged in, 403 no permission, 404 not in your organisation, 409 not possible now, 422 `data.errors`. Exact fields are in `/docs`.

## Behaviour that changed

| Before | Now | Frontend |
|---|---|---|
| The setup of a job locked when the first candidate **started** | It locks when the first person **applies or is invited**, and never opens again | Show the setup read only when `setup.jobs[].is_locked`. Offer "Duplicate job" |
| No detail of a job could change after an application | The title still can | Use `jobs[].can_edit_title` for the title and `can_edit` for the rest |
| A template was chosen for the campaign | It is chosen for each job | Remove the choice from "New campaign". `template` in `POST /campaigns` is optional |
| At most 2 HR and 3 job questions were asked | Every approved question is asked, the same for everyone | Show `warnings` of a round when they do not fit the time |
| Interviewers: `hr`, `domain`, `manager` | Also `technical` and `culture`, in every `asked_by` and `role` | Add the two labels |

The candidate list, dates, openings and status can always change.

## Templates

| Method and path | Permission | Use |
|---|---|---|
| `GET /templates?search=&page=&page_size=` | `templates.read` | `ready_made` (Campus drive, Lateral IT, Sales) and `items` (saved ones) |
| `GET /templates/{template_id}` | `templates.read` | Preview with `setup` |
| `POST /templates` `{name, campaign_id, job_id}` | `templates.create` | "Save as template" |
| `PATCH /templates/{template_id}` `{name}` | `templates.update` | Rename |
| `DELETE /templates/{template_id}` | `templates.delete` | Delete. Jobs made from it stay |
| `POST /campaigns/{campaign_id}/jobs/from-template` `{template_id, title?, updated_at}` | `campaigns.update` | "Add job from template", 201 |
| `POST /campaigns/{campaign_id}/jobs/{job_id}/duplicate` `{updated_at}` | `campaigns.update` | "Duplicate job", 201 |

- `template_id` is the `id` from the list. For ready-made ones it is `campus`, `lateral` or `sales`. These have `is_ready_made: true` and cannot be renamed or deleted.
- `updated_at` is `setup.updated_at` of the campaign, unchanged.
- The last two return `{job_id, campaign}`. Open the setup of `job_id`. **Nothing in it is approved**, so HR goes through the usual screens once.
- In a published campaign the new job is `inactive`. Make it `active` after it is finalised.
- "Save as template" gives 409 with `data.missing` until every part of the job is approved.
- `setup.jobs[].source_template_id` says where a job came from, or null.
- "Start from scratch" is a normal new job in `PATCH /campaigns/{campaign_id}`.

```json
{
  "status_code": 201,
  "message": "Job added from the template. Check it and approve each part.",
  "data": {"job_id": "550e8400-e29b-41d4-a716-446655440000", "campaign": {"id": "6fa459ea-ee8a-4ca4-894e-db77e160355e"}}
}
```

## Interviewers and mix

`PUT /rounds/{step_id}/interview-setup` (`campaigns.update`), before AI writes the questions:

```json
{
  "updated_at": "2026-12-25T10:00:00.123456Z",
  "interviewers": [
    {"role": "hr", "section": "Introduction", "focus": ""},
    {"role": "technical", "section": "Backend skills", "focus": "APIs and databases"}
  ],
  "resume_percent": 30
}
```

- 1 to 5 interviewers, each role once, in the order they speak. `resume_percent` is 0 to 50. 30 means 70% must-ask questions and 30% about the resume.
- The current choice is `interview_setup` of the round, and null for other kinds.
- A change removes the approval of this round. 409 when the round is not an interview, or the job is locked or finalised.
- `warnings` of a round (new) does not block the approval. `problems` still does.

## Questions about the resume

Show them on the candidate page once the candidate is in the interview stage. AI prepares them by itself when the interview time is set.

| Method and path | Permission | Use |
|---|---|---|
| `GET /applications/{application_id}/resume-questions` | `candidates.update` | The list, `status`, `must_ask`, `planned`, `can_edit` |
| `POST /applications/{application_id}/resume-questions/suggestions` `{replace_edits}` | `candidates.update` | Prepare again, 202 with `job_id` |
| `PATCH /applications/{application_id}/resume-questions/{question_id}` | `candidates.update` | Change one |
| `DELETE /applications/{application_id}/resume-questions/{question_id}` | `candidates.update` | Remove one |

| `status` | Show |
|---|---|
| `off` | This interview has no resume questions |
| `not_started` | Prepared when the interview time is set |
| `preparing` | Loading. Follow `job` |
| `ready` | The list. It can be empty when the resume says little about the skills |
| `no_resume` | Only the must-ask questions are asked |
| `failed` | Offer "Try again" |

- 409 once the interview has started: `can_edit` is false then.
- 409 when a person changed a question and `replace_edits` is false. Ask first, then send `true`.
- 422 when a question is about something personal, such as age, family, religion or health.

## Report

`GET /applications/{application_id}` (candidate page) has two new fields:

| Field | Meaning |
|---|---|
| `recommendation` | `label_text`, `confidence`, `summary`, `reasons[]`, `skills_not_covered[]`, `note`, `is_outdated`, `is_simulated`. Null when there is none, or for an interviewer who has not rated yet |
| `recommendation_job` | The latest AI request, to show loading or failure |

- Labels: `recommend_advance`, `review_further`, `not_recommended`.
- Always show `note`: "AI recommends, a recruiter decides." The decision of the recruiter is still in the decisions, and the label never changes the stage.
- Each reason has `attempt_id` and either `question_id` or `turn_id`. Link it to that answer.
- `POST /applications/{application_id}/recommendation` (`reports.create`, 202) asks again. Offer it when `is_outdated` is true. 409 before the first finished round.

The answers of a candidate have:

| Field | Where | Meaning |
|---|---|---|
| `source`, `source_text` | Each interview question | `must_ask`, `resume`, `follow_up` or `own_answer` |
| `covered_points`, `missed_points` | Each mark | Null when AI did not check them, for example in old marks |
| `skills_not_reached` | Each interview | Skills without an answer |

The data notice of a campaign has version 2 and says that the interview can ask about the resume.

## Not included

- Candidates still cannot take a work task, a roleplay or an external round, and one job runs one test and one interview.
- Group discussions.
