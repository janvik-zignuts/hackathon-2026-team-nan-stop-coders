# Campaign flow: rules

## Who decides

- AI drafts and marks. It never moves, rejects or selects anyone.
- A stage changes only through a decision in `src/reviews`. The one exception is a new application, which starts in the first step when `first_step_access` is `open`.
- Eligibility rules only flag people. "Accept anyway" saves a reason and keeps the rule result.
- A warning never changes a mark. The resume match is not part of a score.

## Setup and locking

- Skill shares and step shares must each total 100 before approval. An edit removes the approval of that part.
- After the first attempt starts, skills, steps and questions are locked. Rules, monitoring, dates and reviewers can still change.
- `draft` -> `published` <-> `paused` -> `closed`. A closed campaign is copied, never reopened.

## Scores

- Calculated when read, never stored. A left-out step gives its share to the other step.
- The latest finished try counts. Earlier tries stay visible.
- A mark changed by a person keeps its first value in `first_score`, and marking jobs never overwrite it.

## Time

- The server owns the clock. The worker submits tests that ran out of time.
- An interview pauses after 20 seconds without contact. After 10 minutes the state is `needs_team`, and a person chooses: continue (24 hours to come back), end, or a second try.
- The plan of the organisation can limit interviews: the free plan allows 2 candidates in total. The next candidate gets `interview_limit_reached` when starting. Another try of the same candidate is free.
- A person on hold cannot start a step, but can finish one that is already running. The API answers `step_not_available`, so the hold stays hidden.
- Approved extra time is 1.5 times the minutes, for steps that start later.

## Privacy

- Links hold a random token. Only its hash is saved, and the outbox stores a placeholder instead of the link.
- An email that already applied gets a new link by email. The API never opens that application or says that it exists.
- Candidates never receive marks, reasons, holds, correct options or hidden tests.
- Completing a deletion request cannot be undone. It removes personal data, the resume file, answers, mark values, warnings and ratings. The stage and the counts stay, and the score shows as incomplete.
- A replaced resume file is permanently removed from storage. Its `file_asset` row is soft-deleted.

## Background work

| Job | Does |
|---|---|
| `suggest_setup` | Drafts skills, rules, steps and questions |
| `match_resume` | Reads a resume without personal details and compares it with the skills |
| `mark_attempt` | Marks written, case and interview answers |
| `send_message` | Creates the personal link and sends one email |

The worker also checks expired attempts every minute. With `AI_PROVIDER=demo`, suggestions are prepared examples, the match uses words, and people mark written answers.

## Known limits

Rate limits are kept in memory for each API process. Behind a proxy, uvicorn must trust the forwarded address, or everyone shares one limit.
