# Campaign flow: change 06, section settings, comparing and reviewed reports

- **Date:** 2026-12-25
- **Status:** implemented on `feat/voice-interview-rounds`; not merged or deployed; static checks only, not run
- **Changes:** [change 05](2026-12-25-campaign-flow-change-05.md)
- **Before use:** run `alembic upgrade head`, and restart the API and the worker

## Changed

| API | Before | Now |
|---|---|---|
| `PUT /rounds/{step_id}/interview-setup` (`campaigns.update`) | `role`, `section`, `focus`, `resume_percent` | Also `minutes`, `weight`, `max_questions`, `max_follow_ups`, `name`, `voice`, `tone`, `strictness`, `extra_question_skill` for each interviewer |
| Interview questions: create, update, read | | Also `difficulty` (default `medium`) and `answer_seconds` (30 to 300, or null) |
| `GET /applications/{application_id}` | | Also `reviewed_at`, `reviewed_by` and `steps[].not_asked` |
| `GET /applications/{application_id}/answers` | | Also `not_asked[]` for each attempt, and the sources `ai_live` (made up by AI in the call) and `team` (added with the voice invitation) |
| `score.steps[]` in lists and reports | | Also `not_asked` |

## New

| API | Permission | Errors |
|---|---|---|
| `GET /campaigns/{campaign_id}/jobs/{job_id}/compare?ids=` (`compare_applications`) | `candidates.read` | 422: not 2 to 4 people, or someone is not in this job |
| `PUT /applications/{application_id}/reviewed` (`set_application_reviewed`) `{reviewed}` | `candidates.update` | 404 |

## Behaviour to know

- All new request fields are optional, so older requests still work. But `interview-setup` replaces everything: a new field that is left out goes back to its default.
- An interview in which a must-ask question was never asked has `score: null`, and the total is `incomplete`. This also changes the score of interviews from before this change, when not every question was asked.
- These settings now lead the [voice interview](2026-12-25-voice-interview-initial.md): one part of the call for each section. `verviq.role_type` can therefore also be `technical` or `culture`. The recording is chosen in the voice invitation (`recording_mode`).
- With `weight` on the sections, the interview score is the weighted average of the sections. Without it, the weights of the skills decide, as before.
