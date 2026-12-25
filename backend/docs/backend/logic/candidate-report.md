# Candidate report

Status: backend implemented on `feat/api-report-generation`; not merged. Static checks only: it has not run against a database or a real AI model. The frontend is not connected.

After the last round, AI writes a report about the candidate. A person reads it and decides. Code: `src/reports/`. For the frontend: [change 13](../../frontend/integrations/2026-12-26-campaign-flow-change-13.md).

## What changed

| Area | Before | Now |
|---|---|---|
| AI text | Label, confidence, summary, reasons | Also a headline, 2 or 3 questions to ask next, and a `kind` (`strength` or `explore`) for each reason |
| Start | After the round with the last position | When every round that counts is finished. Also after leaving a round out or putting it back |
| Demo mode, or no AI key | Only when someone asked | By itself, from the scores |
| Asking again | Only wrote the recommendation again | When all rounds are finished and marking failed, it marks first and the report follows |
| Reading it | Several requests | `GET /applications/{application_id}/report` |
| Deleting a candidate's data | Cleared the summary and reasons | Also clears the headline and questions |

## Flow

1. A round ends, and `mark_attempt` marks it. A group discussion that counts is scored at the same time.
2. Whichever is done last calls `queue_recommendation` in `src/attempts/tasks.py`.
3. `queue_report_when_finished` in `src/reports/service.py` adds the job `recommend_application` when every round that is not left out is finished.
4. The worker sends the marked answers to the AI, without the name, resume or warnings. It drops reasons without an answer behind them and texts about honesty or the person, then saves one row in `recommendation`.
5. `get_report` puts the saved text together with scores, rounds and checks each time it is read.

## State

`find_report_state` in `src/reports/utils.py`. The first line that is true decides.

| State | When |
|---|---|
| `removed` | The candidate's data was deleted |
| `ready` | A text is saved. `is_updating` is true while a newer one is made |
| `not_started` | No round was started |
| `preparing` | The text is being written, or all rounds are finished and marking or scoring still runs |
| `needs_team` | A round stopped and waits for the team |
| `in_progress` | A round is still open |
| `no_answers` | The job ended without anything to write about |
| `failed` | Everything else, such as failed marking, or rounds that ended before this change |

## Rules

- Scores come only from the marks and, when it counts, the group discussion. They are calculated when read. The voice assessment adds only its limits and the number of hints.
- The report has no recommendation label. The label stays in `GET /applications/{application_id}`.
- Checks (browser warnings and voice events) are listed apart from the scores and change none of them.
- An interviewer sees no text, scores or skills before rating. The candidate never sees the report.
- A changed mark makes the text outdated. It is not written again until someone asks.

## Database

Migration `a9c4e7f2b6d1`, after `c3f7a9d1e524`:

| Column of `recommendation` | Type | Existing rows |
|---|---|---|
| `headline` | text, required | Empty text |
| `next_questions` | JSONB list, required | Empty list |

It also updates the comment of `reasons`. The downgrade removes both columns with their content.

## Before use

```bash
alembic upgrade head
```

Then restart the API and the worker. No new environment variables or packages.

## Limits

- Recommendations from before this change show as outdated until someone makes them again.
- No report without rounds, such as for a direct candidate who still waits for the hiring setup of the job: the API answers 404.
- No PDF from the server, no list of reports and no email when a report is ready.
