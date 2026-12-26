# Campaign flow: rules

## Who decides

- AI drafts and marks. It never moves, rejects or selects anyone.
- AI marks are suggestions. A person can change each one.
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

- `application.type` is `CAMPAIGN` with a `campaign_job_id`, or `NORMAL`. `NORMAL` applications are made by HR without a campaign. They get a `campaign_job_id` when they join the hiring setup of their job: see [direct-candidates.md](direct-candidates.md).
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
- The database refuses the same changes with triggers (`tr_*_locked`), for everything that goes around the API. A locked setup is never changed: add a new job instead.
- Removing a job removes its setup too.
- The hiring setup of one job, for people without a campaign, opens when it is finalised, without publishing.
- Publishing checks every active job: it must be finalised, and candidates must be able to take each of its rounds. A job added after publishing must be `inactive` until its setup is complete and approved. Making it `active` runs the same checks.
- AI prepares one job at a time: in a draft, or an inactive job that nobody applied for. They fill in who can apply only in a draft, when it is empty or the campaign has one job.
- `draft` -> `published` <-> `paused` -> `closed`. A closed campaign is never reopened: create a new one. There are no copies and no templates.

## Scores

- Calculated when read, never stored. A left-out step gives its share to the other steps.
- The latest finished try counts. Earlier tries stay visible.
- A mark changed by a person keeps its first value in `first_score`, and marking jobs never overwrite it.

## Marks

| Round | One mark for | First marked by |
|---|---|---|
| Test: choice | Each question | The correct option |
| Test: written, case | Each question | AI |
| Test: code | Each question | AI, which reads the code. It is not run |
| Interview | Each main question | AI |
| Work task | Each line of the scoring guide (`mark.criterion`) | AI, in one request for all lines. With hidden tests, for code or a project, they mark the lines with `by_tests` |

- AI reads text, PDF, Word, CSV and Excel files (cells with their formulas), and looks at pictures. Pictures are made smaller and lose hidden data, such as the place of a photo, before they are sent. AI cannot open links or read scanned PDFs, so a person marks the lines that need them.
- A mark that comes from a picture has a reason like `Picture 1: …` in place of a quote. When the chosen model refuses pictures, AI marks the rest and a person looks at them.
- HR can give up to 5 files with a work task (`content.attachments`). AI gets their text too, but not their pictures, to understand the task. A round in which nothing was handed in gets 0.
- Test questions and options are mixed for each attempt. The order comes from a hash of the attempt ID, so it is not stored, and answers keep the original option index. `attempt.is_shuffled` is false for tests from before this.

## Running code

- Only the code of a work task runs (`submit_as` `code`). Its `content.code_tasks` has up to 3 separate problems, each with a title, description, starter code, examples and hidden tests. Older content with one `code_task` is read as problem 1 (`code_runs.utils.list_problems`). The candidate runs the examples or own input of each problem, and the hidden tests run once after submitting. Code in an online test is only read by AI.
- The share of hidden tests that passed is the mark of every line with `by_tests`. A line with `problem` counts the tests of that problem, and a line without it counts those of all problems together. AI suggests the other lines, reads the code of every problem, and does not know the result.
- The problems are tested one after the other, and each result is saved at once (`code_run.problem`), so a new try of the job skips the finished ones. A problem without code gets 0 when another one has code. Without any code, a person marks the lines.
- AI chooses 1 to 3 problems, about 20 minutes each, never more than fit in the minutes. HR can ask for a number with `number_of_problems` on `POST /rounds/{step_id}/suggestions`, or change the list. Too many for the minutes gives a warning and blocks nothing.
- `code_run.question_id` is empty for a work task. Rows with a question are from tests before this change.
- Code of candidates runs only at E2B (`src/e2b/client.py`): a new sandbox for each run, without internet, removed afterwards. It never runs on our server.
- `src/code_runs` is the judge. It starts the program once for each test, with one input at a time and a time limit, and compares the output itself. The right outputs never go to the sandbox. Spaces at the end of a line do not count.
- After 3 tests that are too slow, the rest count as too slow.
- Without `E2B_API_KEY`, or when E2B does not work after 3 tries, a person marks the lines with `by_tests`. Java and C++ also need the kits.
- Nobody runs a right solution against the hidden tests of `code_tasks`, so a warning asks HR to read them. A project has such a check.

## Projects

- A work task with `submit_as` `project` has several files, a kit, visible tests, hidden tests and a live preview. `src/projects` runs them.
- A kit is a computer at E2B with everything installed. The files are in `scripts/kits`, and `python -m scripts.build_code_kits [name]` builds them. Set `E2B_KITS_READY=true` afterwards. To add a package, change the kit and build it again. No candidate has internet in the sandbox.
- After submitting, own test files are left out, the hidden tests are added, and everything runs in a new sandbox. The share that passed is the mark of every line with `by_tests`. AI suggests the other lines from the files that the candidate changed.
- When AI writes a project, it also writes a solution. The hidden tests must pass with it, and not all pass with the starter files. `test_count` saves how many there are. Without that number the team sees a warning, and `check_problems` says what the check found.
- After a person changes the files, the earlier check no longer counts. `POST /rounds/{step_id}/project/check` checks the saved files again. It never changes the approval.
- The tests run in the same computer as the code, so a dishonest project could fake a result. The team sees the files and every test, and can change the mark.
- A preview has a public address that is hard to guess, holds only the candidate's own files, and closes after 10 minutes. `E2B_MAX_PREVIEWS` limits how many are open.

## AI recommendation

- After every round that counts is finished and marked, `recommend_application` saves one row in `recommendation`: label, confidence, headline, summary, questions to ask next, and reasons that each point to one answer. Leaving out the last open round, or putting one back, also starts it (`reports.service.queue_report_when_finished`). It never sees the name, the resume or the warnings, and never changes a stage.
- The server lowers the confidence: `low` with fewer than 3 marked answers, at most `medium` when a mark or a must-have skill is missing.
- A mark that changes later makes it outdated. A person can ask again. The decision of the recruiter is saved separately in `decision`.

## Report

Flow, states and database: [candidate-report.md](candidate-report.md).

- `GET /applications/{id}/report` puts saved results together when it is read. Only the AI text is stored.
- Its scores come only from the marks. The assessment of a voice interview adds only its limits and the number of hints, so an answer never has two scores.
- It has no recommendation label. Checks are listed apart from the scores and change none of them.
- An interviewer sees no text, scores or skills before rating. The candidate never sees the report.

## Time

- The server owns the clock. The worker submits rounds that ran out of time. Only an interview can pause.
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
| `check_project` | Runs the hidden tests of a project with its solution |
| `match_round_request` | Finds the closest round for HR's own words |
| `match_resume` | Reads a resume without personal details and compares it with the skills |
| `prepare_resume_questions` | Writes the interview questions about one candidate's resume |
| `mark_attempt` | Runs the hidden tests of a work task, and marks code of a test, written, case and interview answers and rounds with a scoring guide |
| `run_code` | Runs the code of a work task while the candidate waits |
| `run_project` | Tests or opens a project while someone waits |
| `recommend_application` | Sums up the marked answers as a recommendation and writes the text of the report |
| `send_message` | Creates the personal link and sends one email |

The worker also checks expired attempts every minute. With `AI_PROVIDER=demo`, suggestions are prepared examples, the match uses words, and people mark written answers. The recommendation is then made from the scores after the last round, also while marks are missing. Someone can ask for it again.

## Known limits

Rate limits are kept in memory for each API process. Behind a proxy, uvicorn must trust the forwarded address, or everyone shares one limit.

## Campaigns pick jobs

Since December 26, 2026 a job is made and set up only in Openings. This replaces everything above about making or preparing a job inside a campaign.

- `POST /campaigns/{id}/jobs/from-opening` links the job and copies its skills, rounds, questions, approvals and `finalised_at`. The job must be **ready**: its setup is finalised and it is not closed. The monitoring of the campaign wins over that of the setup.
- Every change of skills, rounds or questions goes through `prepare_setup_change`, which refuses a normal campaign.
- `POST /campaigns/{id}/jobs/{job_id}/sync` replaces the copy, only in a draft and before anyone was added. The copy is up to date while its `finalised_at` equals that of the setup.
- The details are on the `job` row, so all campaigns show a change at once. They lock at the first application or invite, except the title, openings and status.
- AI's suggestion of who can apply is saved with the setup. The first pick fills it in for a draft where nobody chose anything. It still needs approval.
- Locks are taken in the order job, campaign, setup.

## Adding people from their resumes

`POST /campaigns/{campaign_id}/candidates/from-resumes` adds people whose resumes were read with `POST /resume-readings` (code: `direct_candidates.service.add_campaign_resumes`).

- The campaign must be open for the upload of a list, and new people are added in the same way: `CAMPAIGN`, the rules, the first round, the lock of the setup, and the `added_by_company` email.
- The person, the resume, its match and the email are saved together, so the resume is there before the person has the link. One refused person does not stop the others.
- Someone already in the campaign is only reported. With `attach_to_existing` the file becomes their resume: an earlier file and reading are removed, the match starts again, and no email is sent. Their details and position do not change.
- Someone in progress elsewhere is refused.
- A deletion request also clears the reading and `application_profile`. When HR confirmed the consent stays.
