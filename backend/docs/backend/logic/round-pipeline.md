# From a job to finalised rounds

Goes from a job to a setup that is ready to publish. Code: `src/campaigns` (skills, the plan, publishing) and `src/rounds` (AI plan, content, approval of a round, finalising). In the code a round is a `step`: one row of `campaign_step`.

## Kinds of round

AI never invents a kind. It chooses from this list, and fills in the name, topics and content. Candidates can take every kind.

| Kind | Proof of a skill | Content | Code of the candidate's side |
|---|---|---|---|
| `test` | `know` | `test_question` rows | `src/attempts` |
| `interview` | `explain` | `interview_question` rows | `src/interviews`, `src/voice_interviews` |
| `work_task` | `make` | `campaign_step.content` | `src/work_tasks`, `src/code_runs` for code, and `src/projects` for a project |
| `group_discussion` | None of its own: also checks `explain` | `campaign_step.content` | [Live call with AI people](group-discussions.md) |

The content of a work task always has `criteria`: skill, what to look for and marks. The marks total 100.

Handling people and work with hands have no round of their own. Candidates can only talk about them, so they use `explain`. When HR asks for such a round (`match_round_request`), AI gives the closest kind and says in `reason` what it does not cover.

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
- `rounds/utils.py` holds the rules: `find_plan_problems` (1 to 10 rounds, shares of 100, a skill for each round, every must-have skill in a round) and `find_content_problems`. Every must-have skill of a round needs a question or a line in the scoring guide.
- `find_run_problems` decides what can be published: every kind in `RUNNABLE_KINDS`, in any order, and as often as needed. `application.stage` is the kind of the current round, and `application.current_step_id` says which one. Never find a round by its kind alone.

## Group discussion

One candidate with 2 to 5 AI people, 5 to 20 minutes. It has no scoring guide on skills: it is scored on [competencies](group-discussion-scores.md). `CALL_KINDS` in `src/campaigns/constants.py` holds the kinds that are a live call at an offered time: AI interviews and group discussions. Rounds saved before December 26, 2026 for a group of candidates are read as a topic with a brief.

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
- AI suggests a code question for the test when the job needs coding, which AI reads and nobody runs. Code that runs is a work task: `code` for one program, `project` for several files.
- An uploaded job description file is stored, but not read.
