# Voice interviews: change 06, AI writes every question, and skills are optional

- **Date:** 2026-12-26
- **Status:** implemented on `feat/live-interview-questions`; not merged or deployed
- **Verification:** static checks, and a local check of the plan and the order of questions without a call or an AI request. Never tried in a real call
- **Changes:** [change 01](2026-12-26-voice-interview-change-01.md) (own questions) and [campaign flow initial](2026-12-25-campaign-flow-initial.md)

The interviewer now asks what fits the job, its level, the resume and its own role. A management job no longer gets questions such as "what is a tuple". Nothing is prepared for an interview round: only online tests and work tasks have prepared content.

## Before and after

| Part | Before | Now |
|---|---|---|
| Main questions of a voice interview | Saved questions, word for word | Written by AI during the call |
| `questions` in `POST /api/v1/applications/{id}/voice-interviews` | Always asked | Still accepted and saved, but not asked |
| `steps[].skill_ids` | Needed for each round, and every must-have skill in one | Optional. Empty: all skills of the job |
| Approving or publishing an interview round | Needed at least one question, and none of a removed interviewer | Needs no questions |
| `DELETE /api/v1/interview-questions/{id}` | 409 for the last one of a published interview | Allowed |
| `POST /api/v1/campaigns/{campaign_id}/rounds/content/suggestions` (all rounds) | Also wrote interview questions | Skips interviews |
| `POST /api/v1/rounds/{step_id}/suggestions` and `.../questions/{question_id}/suggestions` for an interview | Wrote questions | 409, "AI writes the questions of an interview while it runs. Nothing is prepared." |
| Interview in writing (approved `text_only`) | Saved questions | General questions for each interviewer, then AI questions from the resume |
| `/api/v1/applications/{id}/resume-questions` | For everyone | Only for people who answer in writing. For others: `planned` is 0 and asking AI gives 409. `must_ask` is always 0 |
| `warnings` of an interview round | Whether saved questions fit the time | No longer about questions |
| Source of an answer in the report | `must_ask`, `resume` or `team` | `ai_live` |
| `not_asked` in reports | Counted | 0 for these calls, so the round gets its score |

No field, endpoint, permission or error code was added or removed.

## What the frontend has to do

- **Rounds:** do not require a skill. Done in `roundsStep.tsx`.
- **Questions and tasks:** show no questions and no "Write with AI" for an interview, only who asks and a note. Done in `roundsContentStep.tsx` and `campaignQuestionsSection.tsx`; the interview question form and its hooks are removed.
- **Invitation:** hide the field for extra questions, if there is one, because they are not asked.
- **Job form:** ask for the years of experience. They set the level of the questions; without them AI uses the title and description.

## Rollout

1. The voice agent first: an older one refuses the new plans.
2. Then the API and the worker.

An interview that has already started keeps its old plan. Migration and environment variables: none.
