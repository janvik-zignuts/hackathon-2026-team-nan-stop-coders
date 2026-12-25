# Campaign flow: change 14, code runs in the work task, not in the online test

- **Date:** 2026-12-26
- **Status:** implemented on `feat/practical-code-tests`; not merged or deployed; static checks only, not run
- **Changes:** [change 08](2026-12-26-campaign-flow-change-08.md), and the work task of [change 07](2026-12-26-campaign-flow-change-07.md)
- **Before use:** `alembic upgrade head`, then restart the API and the worker
- **Environment variables:** none new

| Round | Before | Now |
|---|---|---|
| Online test, `code` question | The candidate ran the examples, and hidden tests gave the mark | Nothing runs. AI reads the code and suggests the mark, with a reason and a quote |
| Work task with `code` | Code was only read by AI | The candidate runs examples and own input. Hidden tests mark the lines with `by_tests`, AI suggests the others |
| Work task with `project` | | No change |

Paths start with `/api/v1`.

## APIs

| API | Change |
|---|---|
| `POST /candidate/attempts/{attempt_id}/run` (`run_code`) | **Breaking.** Only for a work task with `code`. `question_id` is gone from the request and the answer. In an online test it answers 409 |
| `GET /candidate/attempts/{attempt_id}/runs/{run_id}` (`get_code_run`) | **Breaking.** `question_id` is gone |
| `GET /candidate/attempts/{attempt_id}/work-task` | New `code_task`: `languages`, `can_run`, `starter`, `sample_tests`. Null without `code`, and after submitting |
| `PUT /candidate/attempts/{attempt_id}/work-task` | 422 on `language` when the task has a `code_task` that does not offer it |
| `PUT /rounds/{step_id}/content` | New optional `content.code_task`: `starter`, `sample_tests` (up to 5), `hidden_tests` (up to 20). `criteria[].by_tests` also works with it |
| `GET /applications/{application_id}/answers` | New `attempts[].code_result` for a work task. `test_answers[].code_result` stays only for older tests |
| Test question APIs | `code.sample_tests` and `code.hidden_tests` are optional. Hidden tests are not used any more |

Request to run code. Without `custom_input` the examples run:

```json
{"language": "python", "code": "print(1)", "custom_input": null}
```

Content of a work task with code, shortened:

```json
{
  "kind": "work_task",
  "brief": "Read two whole numbers from one line, and print their sum.",
  "submit_as": ["code"],
  "code_task": {
    "starter": {"python": "# Read the input and print the answer\n"},
    "sample_tests": [{"input": "1 2", "output": "3"}],
    "hidden_tests": [{"input": "-4 4", "output": "0"}]
  },
  "criteria": [
    {"skill_id": "…", "text": "The program gives the right answer", "marks": 70, "by_tests": true},
    {"skill_id": "…", "text": "The code is easy to read", "marks": 30, "by_tests": false}
  ]
}
```

| Errors of `run_code` | Meaning |
|---|---|
| 409 | Not a work task, submitted, time over, the last run is not finished, or 200 runs are used |
| 422 | The task does not ask for code, does not offer the language, or has no examples and `custom_input` is null |
| 503 | Code cannot be run right now. The work is still saved |

## Behaviour to know

- Running does not save. Keep using `PUT …/work-task`.
- With `code_task: null` the candidate chooses any language and can only run own input, and AI suggests every mark.
- With hidden tests, at least one line needs `by_tests`. `problems` of the round says so.
- A language can be missing in `can_run`. The code can still be handed in, and a person marks the lines with `by_tests`.
- Hidden tests never go to the candidate.
- Nobody checks automatically that the hidden tests are right, so `warnings` asks HR to read them.
- Code of online tests that already has a mark from hidden tests keeps it.

## In the frontend

Done in this change: the online test has no "Run the examples" button, and `useRunCode` has the new request. Still to build: the work task page of the candidate, the form for `code_task`, and `code_result` in the review.
