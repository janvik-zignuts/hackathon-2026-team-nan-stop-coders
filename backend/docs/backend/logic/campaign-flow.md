# Campaign flow: rules

## Who decides

- AI drafts and marks. It never moves, rejects or selects anyone.
- A stage changes only through a decision in `src/reviews`. The one exception is a new application, which starts in the first step when `first_step_access` is `open`.
- Eligibility rules only flag people. "Accept anyway" saves a reason and keeps the rule result.
- A warning never changes a mark. The resume match is not part of a score.

## Jobs, campaigns and applications

| Table | One row for |
|---|---|
| `job` | Each position. Several campaigns can use the same job |
| `campaign_job` | Each job in each campaign, with its own openings and status |
| `candidate` | Each person in an organisation |
| `application` | Each person and job. `campaign_job_id` says in which campaign |

- `application.type` is `CAMPAIGN` with a `campaign_job_id`, or `NORMAL` without one. A check constraint keeps this true. `NORMAL` applications are made by HR without a campaign: see [direct-candidates.md](direct-candidates.md).
- `application.campaign_id` repeats the campaign of `campaign_job_id`, so lists need no extra join. One foreign key covers the campaign job, campaign, job and organisation together, so they always match.
- A person applies for one job in a campaign, and has **one application in progress in the organisation**, from any channel. Selected, rejected and withdrawn ones do not count, so they can apply again later. Two partial unique indexes keep this true: `uq_application_campaign_id_candidate_id` and `uq_application_active_candidate`. Links, attempts, scores and decisions belong to the application.
- `candidate.type` and `candidate.source` are set when the person is first added, and never change after that. The application has its own `type` and `source`.
- Skills, steps, questions and their approvals belong to a job in a campaign (`campaign_job_id`). The same job in another campaign has its own setup.
- Who can apply, dates, monitoring and reviewers belong to the campaign and are the same for all its jobs.
- The details of a job lock when someone applies for it, and cannot change from a campaign while another campaign uses the job. A job with applications is made inactive, never removed.

## Setup and locking

- The setup of a job goes in order: skills, rounds, content of each round, finalise. See [round-pipeline.md](round-pipeline.md).
- Skill shares and step shares must each total 100 before approval. An edit removes the approval of that part.
- The first application or invite locks the setup of that job (`campaign_job.scoring_locked_at`, set by `jobs.service.lock_setup`): details except the title, skills, rounds, interviewers and questions. It never opens again. Its other jobs stay open. Title, openings, status, rules, monitoring, dates and reviewers can still change.
- The database refuses the same changes with triggers (`tr_*_locked`), for everything that goes around the API. To change a locked job, duplicate it: see [templates.md](templates.md).
- A new job starts without skills and rounds. New rounds get the monitoring of the campaign. Removing a job removes its setup too.
- Publishing checks every active job: it must be finalised, and candidates must be able to take each of its rounds. A job added after publishing must be `inactive` until its setup is complete and approved. Making it `active` runs the same checks.
- AI prepares one job at a time: in a draft, or an inactive job that nobody applied for. They fill in who can apply only in a draft, when it is empty or the campaign has one job.
- `draft` -> `published` <-> `paused` -> `closed`. A closed campaign is copied, never reopened.

## Scores

- Calculated when read, never stored. A left-out step gives its share to the other step.
- The latest finished try counts. Earlier tries stay visible.
- A mark changed by a person keeps its first value in `first_score`, and marking jobs never overwrite it.

## AI recommendation

- After the last round is marked, `recommend_application` saves one row in `recommendation`: label, confidence, summary, and reasons that each point to one answer. It never sees the name, the resume or the warnings, and never changes a stage.
- The server lowers the confidence: `low` with fewer than 3 marked answers, at most `medium` when a mark or a must-have skill is missing.
- A mark that changes later makes it outdated. A person can ask again. The decision of the recruiter is saved separately in `decision`.

## Time

- The server owns the clock. The worker submits tests that ran out of time.
- A candidate speaks the interview with AI interviewers, or types it: see [voice-interviews.md](voice-interviews.md).
- An interview pauses after 20 seconds without contact. After 10 minutes the state is `needs_team`, and a person chooses: continue (24 hours to come back), end, or a second try.
- An interview needs 1 credit of the organisation, see [billing](billing.md). Without one, the candidate gets `interview_limit_reached` when starting. Another try of the same candidate is free.
- A person on hold cannot start a step, but can finish one that is already running. The API answers `step_not_available`, so the hold stays hidden.
- Approved extra time is 1.5 times the minutes, for steps that start later.

## Privacy

- Links hold a random token. Only its hash is saved, and the outbox stores a placeholder instead of the link.
- An email that already applied for the same job gets a new link by email. The API never opens that application or says that it exists.
- Candidates never receive marks, reasons, holds, correct options or hidden tests.
- Completing a deletion request cannot be undone. It removes personal data, the resume file, answers, mark values, warnings and ratings. The stage and the counts stay, and the score shows as incomplete.
- A replaced resume file is permanently removed from storage. Its `file_asset` row is soft-deleted.

## Background work

| Job | Does |
|---|---|
| `suggest_setup` | Drafts the skills of one job, and who can apply when that is empty |
| `suggest_rounds` | Drafts the rounds of one job, without their content |
| `write_round` | Writes the content of one round |
| `rewrite_question` | Replaces one question |
| `match_round_request` | Finds the closest round for HR's own words |
| `match_resume` | Reads a resume without personal details and compares it with the skills |
| `prepare_resume_questions` | Writes the interview questions about one candidate's resume |
| `mark_attempt` | Marks written, case and interview answers |
| `recommend_application` | Sums up the marked answers as a recommendation |
| `send_message` | Creates the personal link and sends one email |

The worker also checks expired attempts every minute. With `AI_PROVIDER=demo`, suggestions are prepared examples, the match uses words, and people mark written answers. The recommendation is then made from the scores, only when someone asks for it.

## Known limits

Rate limits are kept in memory for each API process. Behind a proxy, uvicorn must trust the forwarded address, or everyone shares one limit.
