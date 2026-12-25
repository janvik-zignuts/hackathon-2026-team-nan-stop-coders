# From a job to finalised rounds

Goes from a job to a setup that is ready to publish. Code: `src/campaigns` (skills, the plan, publishing) and `src/rounds` (AI plan, content, approval of a round, finalising). In the code a round is a `step`: one row of `campaign_step`.

## Kinds of round

AI never invents a kind. It chooses from this list, and fills in the name, topics and content.

| Kind | Proof of a skill | Content | Candidates can take it |
|---|---|---|---|
| `test` | `know` | `test_question` rows | Yes |
| `interview` | `explain` | `interview_question` rows | Yes |
| `roleplay` | `handle_person` | `campaign_step.content` | Not yet |
| `work_task` | `make` | `campaign_step.content` | Not yet |
| `external` | `do_physically` | `campaign_step.content`: instructions and a scorecard | Not yet: the team cannot enter scores |

Content outside questions always has `criteria`: skill, what to look for and marks. The marks total 100.

## Order

| # | Part | AI | Approved by a person |
|---|---|---|---|
| 1 | Skills | `suggest_setup`: 4 to 7 skills with topics, need, weight, reason and proof | `approvals/skills` |
| 2 | Rounds | `suggest_rounds`: 2 to 4 rounds | `approvals/steps` |
| 3 | Content | `write_round`, one job for each round | `rounds/{step_id}/approval` |
| 4 | Final review | None | `finalisation` |

- AI rounds need approved skills, and AI content needs approved rounds. People can also do all of it without AI.
- Only published or active jobs are checked for publishing. An inactive job can wait.

## Checks by code

- AI answers go through `ai_service.generate_checked`: problems are sent back, up to 2 more tries. After that, what can be saved is saved, and the rest shows up as a problem for the person.
- `rounds/utils.py` holds the rules: `find_plan_problems` (1 to 4 rounds, shares of 100, a skill for each round, every must-have skill in a round) and `find_content_problems`. Every must-have skill of a round needs a question or a line in the scoring guide.
- `find_run_problems` decides what can be published. The stage of a candidate has the name of a kind, so one job can run one test and one interview, with the test first. To open another kind, build its candidate or scoring side, extend the stages, and add it to `RUNNABLE_KINDS`.

## Interviewers and must-ask questions

- `campaign_step.interview_setup` holds 1 to 5 interviewers, the section each one leads, and `resume_percent`. An empty value means a round from before this choice: HR, domain and manager, without resume questions.
- AI writes the questions for these interviewers. A question of a removed interviewer blocks the approval (`find_interviewer_problems`).
- Approved questions are must-ask: everyone gets all of them. There is no limit and no random choice. `find_interview_warnings` tells HR when they do not fit the time, at 2 minutes each. It does not block.
- Each interviewer can have its own time, weight, question limit, follow-ups, name, voice, tone, strictness and one extra question by AI. `find_section_problem` refuses a skill that the job does not have. With weights, `reports/utils.score_attempt` scores the interview by section.

## What an edit does

| Edit | Needs approval again |
|---|---|
| Name, topics, proof or score guide of a skill | Skills, and only the rounds that use it |
| Need or weight of a skill | Skills. The rounds only when a must-have skill is now in no round |
| Order, minutes, share or pass mark of a round | The rounds, not their content |
| Name, skills or topics of a round | The rounds, and the content of that round |
| Kind of a round | The rounds. Its content is removed |
| A question or content | That round |

- `edited_at` (plan) and `content_edited_at` (content) say that a person changed something. AI then replaces it only with `replace_edits=true`.
- AI work that started before a person's edit is thrown away: the background job fails with `setup_changed`.
- A skill that AI suggests again under the same name keeps its ID, so its rounds stay.
- From the first application or invite the setup is locked for good, also when that person leaves. See [campaign-flow.md](campaign-flow.md).
- A finalised job is read only until it is reopened. Once people can apply, it cannot be reopened, and the older rules for published campaigns apply.

## Known limits

- With `AI_PROVIDER=demo`, all of it is prepared text, and a second rewrite of the same interview question fails.
- AI suggests a code question when the job needs coding. People can add one to any test. Other coding goes to a work task, which cannot be published yet.
- An uploaded job description file is stored, but not read.
