# Campaign flow: change 13, the candidate report

- **Date:** 2026-12-26
- **Status:** backend implemented on `feat/api-report-generation`; not merged or deployed; static checks only, not run. The frontend is not connected
- **Changes:** [change 05](2026-12-25-campaign-flow-change-05.md) and [change 06](2026-12-25-campaign-flow-change-06.md)
- **Before use:** `alembic upgrade head`, then restart the API and the worker
- **Environment variables:** none new

One request returns everything for the report page of a candidate. AI writes the text by itself after the last round. Paths start with `/api/v1`.

## APIs

| API | Permission | Change |
|---|---|---|
| `GET /applications/{application_id}/report` (`get_application_report`) | `candidates.read`, or `candidates.review` for assigned campaigns | New |
| `POST /applications/{application_id}/recommendation` | `reports.create` | Also makes the report again. When marking failed, it marks first and the report follows |
| `GET /applications/{application_id}` | As before | `skills[].reason`, `recommendation.headline`, `recommendation.next_questions` and `recommendation.reasons[].kind` are new |

## When the report is made

- When every round that counts is finished and marked. Leaving out the last open round, or putting a round back, also starts it.
- In demo mode it is made from the scores (`text.is_simulated`).
- A changed mark does not make a new report. `text.is_outdated` becomes true, and a person asks for it.

## Which page to show

| `state` | Show |
|---|---|
| `not_started` | No round started yet |
| `in_progress` | Rounds are still open. `rounds` shows how far they are |
| `needs_team` | A round stopped and waits for the team. `next_action` says what to do |
| `preparing` | A waiting page. Load again every 5 seconds |
| `ready` | The report. With `is_updating`, keep it on screen and load again every 5 seconds |
| `failed` | A retry button when `can_make_again`. Also for people who finished before this change |
| `no_answers` | Nothing was answered, so there is no report |
| `removed` | The candidate's data was deleted |

## Response

`data`, shortened:

```json
{
  "id": "…",
  "name": "Asha Rao",
  "state": "ready",
  "is_updating": false,
  "can_make_again": true,
  "marks_hidden": false,
  "text": {
    "headline": "Strong on API design, less on databases",
    "summary": "…",
    "strengths": [
      {"kind": "strength", "text": "…", "attempt_id": "…", "question_id": null, "turn_id": "…", "criterion": null}
    ],
    "to_explore": [],
    "skills_not_covered": [{"skill_id": "…", "name": "Testing"}],
    "next_questions": ["How would you find a slow query?"],
    "note": "AI wrote this report. A person must read it before any decision.",
    "is_outdated": false,
    "is_simulated": false,
    "created_at": "2026-12-26T10:00:00Z"
  },
  "questions_answered": 11,
  "questions_total": 12,
  "score": {"status": "complete", "total": 74},
  "skills": [{"name": "API design", "score": 82, "level": 4, "level_text": "Solid", "quote": "…", "reason": "…"}],
  "rounds": [{"name": "AI interview", "share": 60.0, "score": 78, "points": 46.8, "minutes": 24}],
  "limitations": [],
  "hints_used": 1,
  "checks": [{"id": "…", "source": "voice_event", "session_id": "…", "code": "page_hidden", "review": null}],
  "checks_to_review": 1,
  "next_steps": ["Look at 1 moment noted during the rounds.", "Then record your decision."]
}
```

- `text` is null for an interviewer who has not rated yet (`marks_hidden`), also when `state` is `ready`. Show "Rate first, then see the AI score".
- A work task has no questions, so it is not in `questions_total`.
- `points` are rounded for each round, so their sum can differ a little from `score.total`. Show `score.total` as the total.
- `score.total` is null while a mark is missing, also when `state` is `ready`. `rounds[].answers_to_mark` says where.
- The report has no recommendation label. The decision belongs to a person.

## Errors

| Status | When |
|---|---|
| 401, 403 | Not logged in, or no permission |
| 404 | Not found, not in this organisation or not assigned. Also for someone without rounds, such as a direct candidate without an interview from a template |
| 409 | Only `POST …/recommendation`: no round is finished |

## Frontend actions

- Build `/reports/[candidateId]` with this request, where `candidateId` is the application ID. The page still shows "Coming soon", and `reportsService.ts` is not connected.
- Always show `text.note`. Show a banner with "Make again" when `text.is_outdated`.
- Link a reason to its answer in `GET /applications/{id}/answers` by `attempt_id` with `question_id`, `turn_id` or `criterion`.
- `code` and `kind` are codes, so give them labels. `level_text`, `next_steps` and `limitations` are ready to show.
- Checks are not proof. Do not call them cheating, and never mix them with the score.
- Never show the report to the candidate.

## Actions on the page

| Action | Request | Show it when |
|---|---|---|
| Make again | `POST /applications/{id}/recommendation`, no body. Answers 202 | `can_make_again` |
| Decide | `POST /applications/{id}/decisions` with `{"outcome": "select", "reason": "…", "version": 3}` | `allowed.can_decide` |
| Mark as read | `PUT /applications/{id}/reviewed` with `{"reviewed": true}` | `allowed.can_update` |
| Review a warning | `POST /warnings/{check.id}/review` with `{"review": "no_problem", "note": ""}` | `source` is `warning` |
| Review a voice event | `PUT /voice-interviews/{check.session_id}/events/{check.id}/review`, same body | `source` is `voice_event` |

- `outcome` is `move_forward`, `hold`, `end_hold`, `select` or `reject`. `reason` needs 5 characters, except for `end_hold`. Moving to an interview also needs `window`.
- A 409 from a decision with `data.needs_confirmation`: ask the person, then send again with `confirm: true`. With `data.version`, someone else was first: load the report again.
- `review` is `concern`, `no_problem` or `not_sure`. For a warning, `concern` needs a `note`.
- After each action, load the report again.

## From the current page to this API

The page in `features/reports` was built before the API. Its types need these changes:

| Now in `Report` | Use |
|---|---|
| `candidateId`, `name`, `jobTitle` | `id`, `name`, `job.title` |
| `finishedAt`, `minutes` | `finished_at`, and `rounds[].minutes` for each round |
| `headline` | `text.headline`. When it is empty, only `text.summary` |
| `advice` | `next_steps`, a list |
| `getOverallPoints(rounds)` | `score.total`. Do not calculate it |
| `rounds[].code`, `score`, `weight` | `rounds[].name`, `score`, `share`. There can be several rounds of one kind |
| `interviewPoints` (of 5) | `skills`: `name`, `level`, `level_text`, `reason`, `quote` |
| `discussionPoints` | Not in the report. `GET /voice-interviews/{session_id}/discussion-evaluation` has them; the session comes from `GET /applications/{id}/voice-interviews` |
| `hints` | `hints_used`, only a number. Remove "The score already takes this into account" |
| `reviewNotes` | `checks` |
| `strengths`, `gaps` | `text.strengths`, `text.to_explore`, lists |
| `hasTranscript`, `hasCodingTest` | Not in the report. The answers of every round are in `GET /applications/{id}/answers` |
| `decision` | `stage` and `on_hold`. The reasons are in `GET /applications/{id}/decisions` |
| Decisions `shortlisted`, `on_hold`, `rejected` | `select`, `hold`, `reject` |

## Labels for `checks[].code`

| Code | Suggested label |
|---|---|
| `left_screen`, `page_hidden` | Left the page |
| `other_window`, `window_blurred` | Used another window |
| `closed_full_screen`, `fullscreen_left` | Left full screen |
| `copied`, `pasted` | Copied text, Pasted text |
| `no_face`, `many_faces` | No face in view, More than one face in view |
| `possible_other_voice` | Another voice may have been heard |

Show an unknown code as "Something to look at", with `detail`.

## Types

Taken from the API schema. Times are ISO strings.

```ts
export type ApplicationReport = {
  id: string;
  campaign_id: string;
  name: string;
  job: JobBrief;
  type: CandidateType;
  stage: Stage;
  on_hold: boolean;
  version: number;
  state: ReportState;
  is_updating: boolean;
  error_code: string | null;
  can_make_again: boolean;
  marks_hidden: boolean;
  text: ReportText | null;
  finished_at: string | null;
  questions_answered: number;
  questions_total: number;
  score: ScoreSummary | null;
  skills: ReportSkill[];
  rounds: ReportRound[];
  limitations: string[];
  hints_used: number;
  checks: ReportCheck[];
  checks_to_review: number;
  next_steps: string[];
  next_action: NextAction;
  reviewed_at: string | null;
  reviewed_by: string | null;
  allowed: AllowedActions;
};

export type JobBrief = {
  job_id: string;
  title: string;
};

export type CandidateType = 'NORMAL' | 'CAMPAIGN';

export type Stage =
  | 'applied'
  | 'test'
  | 'interview'
  | 'work_task'
  | 'group_discussion'
  | 'selected'
  | 'rejected';

export type ReportState =
  | 'not_started'
  | 'in_progress'
  | 'needs_team'
  | 'preparing'
  | 'ready'
  | 'failed'
  | 'no_answers'
  | 'removed';

export type ReportText = {
  headline: string;
  summary: string;
  strengths: RecommendationReason[];
  to_explore: RecommendationReason[];
  skills_not_covered: SkillRef[];
  next_questions: string[];
  note: string;
  is_outdated: boolean;
  is_simulated: boolean;
  created_at: string;
};

export type RecommendationReason = {
  kind: ReasonKind | null;
  text: string;
  attempt_id: string;
  question_id: string | null;
  turn_id: string | null;
  criterion: number | null;
};

export type ReasonKind = 'strength' | 'explore';

export type SkillRef = {
  skill_id: string;
  name: string;
};

export type ScoreSummary = {
  status: ScoreStatus;
  total: number | null;
  steps: StepScore[];
  skills: SkillScore[];
  below_pass_mark: string[];
};

export type ScoreStatus = 'complete' | 'incomplete' | 'not_started';

export type StepScore = {
  step_id: string;
  kind: StepKind;
  name: string;
  score: number | null;
  below_pass_mark: boolean;
  not_asked: number;
  parts: ScoreParts | null;
};

export type StepKind = 'test' | 'interview' | 'work_task' | 'group_discussion';

export type ScoreParts = {
  interview: number | null;
  discussion: number | null;
  discussion_weight: number;
};

export type SkillScore = {
  skill_id: string;
  name: string;
  score: number | null;
};

export type ReportSkill = {
  skill_id: string;
  name: string;
  weight: number;
  score: number | null;
  group: SkillGroup | null;
  no_evidence: boolean;
  quote: string | null;
  reason: string | null;
  attempt_id: string | null;
  question_id: string | null;
  turn_id: string | null;
  criterion: number | null;
  question: string | null;
  level: number | null;
  level_text: string;
};

export type SkillGroup = 'strength' | 'worth_exploring';

export type ReportRound = {
  step_id: string;
  kind: StepKind;
  name: string;
  finished: boolean;
  left_out: boolean;
  share: number;
  score: number | null;
  points: number | null;
  parts: ScoreParts | null;
  pass_mark: number;
  below_pass_mark: boolean;
  minutes: number | null;
  answers_to_mark: number;
  not_asked: number;
};

export type ReportCheck = {
  id: string;
  source: CheckSource;
  session_id: string | null;
  code: string;
  detail: string;
  seconds: number | null;
  explanation: string | null;
  happened_at: string;
  review: WarningReview | null;
  review_note: string | null;
};

export type CheckSource = 'warning' | 'voice_event';

export type WarningReview = 'concern' | 'no_problem' | 'not_sure';

export type NextAction = {
  code: ActionCode;
  text: string;
  who: ActionOwner;
};

export type ActionCode =
  | 'answer_request'
  | 'session_stopped'
  | 'new_time_requested'
  | 'missed_time'
  | 'set_interview_time'
  | 'review_application'
  | 'add_ratings'
  | 'check_warnings'
  | 'mark_answers'
  | 'next_step'
  | 'final_decision'
  | 'second_try_open'
  | 'step_running'
  | 'step_waiting'
  | 'decided'
  | 'withdrawn';

export type ActionOwner = 'team' | 'candidate' | 'nobody';

export type AllowedActions = {
  can_decide: boolean;
  can_rate: boolean;
  can_change_marks: boolean;
  can_update: boolean;
  can_complete_deletion: boolean;
  next_step: StepRef | null;
};

export type StepRef = {
  id: string;
  kind: StepKind;
  name: string;
};
```

## Known limits

- Recommendations from before this change have no `kind` and no headline. They show as outdated: make them again.
- There is no PDF from the server, no list of reports and no email when a report is ready.
