# Campaign flow: change 16, a work task can have 1 to 3 coding problems

- **Date:** 2026-12-26
- **Status:** implemented on `feat/complete-hiring-flow`; not merged or deployed; static checks only, not run
- **Changes:** the work task with `code` of [change 14](2026-12-26-campaign-flow-change-14.md)
- **Before use:** `alembic upgrade head`, then restart the API and the worker
- **Environment variables:** none new

Each problem has its own title, description, starter code, examples, hidden tests and answer. AI chooses how many fit in the minutes of the round, and HR can change the number. Projects and online tests stay as they are.

Paths start with `/api/v1`.

## APIs

| API | Change |
|---|---|
| `GET /candidate/attempts/{attempt_id}/work-task` | **Breaking.** `code_task` is now the list `code_tasks`, with `problem`, `title` and `description` for each. `work.language` and `work.code` are now `work.code_answers` |
| `PUT /candidate/attempts/{attempt_id}/work-task` | **Breaking.** `code_answers` replaces `language` and `code`. The old fields are ignored, so that code would not be saved |
| `POST /candidate/attempts/{attempt_id}/run` | New optional `problem`, 1 by default. Also in the answer |
| `GET /candidate/attempts/{attempt_id}/runs/{run_id}` | New `problem` |
| `PUT /rounds/{step_id}/content` | **Breaking.** `content.code_tasks` (up to 3) replaces `content.code_task`. New optional `criteria[].problem`. A `code_task` that is still sent is saved as problem 1 |
| Every API that returns the content of a round | **Breaking.** `code_tasks` in place of `code_task`, also for rounds saved earlier |
| `POST /rounds/{step_id}/suggestions` | New optional query `number_of_problems`, 1 to 3. Without it AI chooses |
| `GET /applications/{application_id}/answers` | **Breaking.** `attempts[].code_results` (a list) replaces `attempts[].code_result`. `attempts[].work` has `code_answers`. `test_answers[].code_result` stays |

Content of a work task, shortened:

```json
{
  "kind": "work_task",
  "brief": "This round has two problems. Solve them in any order.",
  "submit_as": ["code"],
  "code_tasks": [
    {
      "title": "Add two numbers",
      "description": "Read two whole numbers from one line, and print their sum.",
      "starter": {"python": "# Read the input and print the answer\n"},
      "sample_tests": [{"input": "1 2", "output": "3"}],
      "hidden_tests": [{"input": "-4 4", "output": "0"}]
    },
    {
      "title": "Longest word",
      "description": "Read one line, and print its longest word.",
      "starter": {},
      "sample_tests": [{"input": "a tall tree on", "output": "tall"}],
      "hidden_tests": [{"input": "one", "output": "one"}]
    }
  ],
  "criteria": [
    {"skill_id": "…", "text": "Problem 1 gives the right answers", "marks": 30, "by_tests": true, "problem": 1},
    {"skill_id": "…", "text": "Problem 2 gives the right answers", "marks": 40, "by_tests": true, "problem": 2},
    {"skill_id": "…", "text": "The code is easy to read", "marks": 30, "by_tests": false, "problem": null}
  ]
}
```

Save the work. Always send every problem, because it replaces what was saved:

```json
{
  "text": "",
  "link": "",
  "code_answers": [
    {"problem": 1, "language": "python", "code": "print(sum(map(int, input().split())))"},
    {"problem": 2, "language": "javascript", "code": "…"}
  ],
  "project_files": []
}
```

Run one problem. Without `custom_input` its examples run:

```json
{"problem": 2, "language": "javascript", "code": "…", "custom_input": null}
```

| Errors | Meaning |
|---|---|
| 422 on `code_answers.{i}.problem` or `problem` | The task does not have this problem |
| 422 on `code_answers` | A problem is there twice |
| 422 on `code_answers.{i}.language` | This problem does not offer the language |
| 422 on `content.criteria.{i}.problem` | The scoring guide uses a problem that is not in the list |
| 422 on `number_of_problems` | Not a practical round, or code cannot be run right now |

## Behaviour to know

- `problem` is the place in the list, from 1. After removing or moving a problem, correct `criteria[].problem` before saving.
- `criteria[].problem` only counts with `by_tests`. Null means the hidden tests of all problems together. Without `by_tests` it is saved as null.
- With `code_tasks: []` and `submit_as` `code`, the brief describes the only problem. The candidate still gets one entry in `code_tasks`, with an empty title and description.
- `problems` of the round names what blocks the approval: a missing description when there are several problems, or hidden tests that no line of the scoring guide uses.
- `warnings` blocks nothing. It says when the problems need more time than the round has (about 20 minutes each), and when a problem has no hidden tests.
- A problem without code gets 0 when another one has code. Its result is in `code_results` with nothing passed.
- When a language cannot run, the lines of that problem wait for a person.
- The limit of 200 runs, and one run at a time, is for the whole task.
- While a suggestion for the round is waiting, a second request returns the same job and keeps the first number.

## In the frontend

- Candidate: one tab for each entry of `code_tasks`, with its own language, code and runs.
- HR: add, remove and order the problems, choose the problem on a `by_tests` line, and an optional number (Automatic, 1, 2, 3) when asking AI for the round.
- Review: show `code_results` and `work.code_answers` by problem.
