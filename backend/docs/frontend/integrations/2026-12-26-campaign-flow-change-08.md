# Campaign flow: change 08, running code

- **Date:** 2026-12-26
- **Status:** implemented on `feat/run-all-rounds`; not merged or deployed. Small programs in Python, JavaScript, Java and C++ were run at E2B with the judge code. The APIs and the worker were not run
- **Changes:** [change 07](2026-12-26-campaign-flow-change-07.md)
- **Before use:** run `pip install -r requirements.txt` and `alembic upgrade head`, and restart the API and the worker
- **Environment variables:** `E2B_API_KEY`, for the API and the worker. Java and C++ need the kits of [change 09](2026-12-26-campaign-flow-change-09.md)

Paths start with `/api/v1`. Both APIs need the candidate session.

| API | Before | Now |
|---|---|---|
| `POST /candidate/attempts/{attempt_id}/run` (`run_code`) | Always `available: false` | 202 with a run that is `running`. `available` is gone. Also accepts `custom_input` |
| `GET /candidate/attempts/{attempt_id}/runs/{run_id}` (`get_code_run`) | | New: the result of the run |
| `GET /applications/{application_id}/answers` | | `code_result` for each code answer |

Request:

```json
{"question_id": "…", "language": "python", "code": "print(1)", "custom_input": null}
```

`data` when it is done:

```json
{
  "id": "…", "question_id": "…", "status": "done",
  "message": "1 of 2 examples passed.", "compile_error": "",
  "results": [
    {"input": "1 2", "expected": "3", "output": "3\n", "error": "", "status": "passed", "passed": true}
  ]
}
```

| Errors of `run_code` | Meaning |
|---|---|
| 409 | Not a test, submitted, time over, the last run is not finished, or 200 runs are used |
| 422 | Not a code question, or a language it does not offer |
| 503 | Code cannot be run right now. The answer is still saved |

## Behaviour to know

- Load the run every second while `status` is `running`. After `failed`, let the candidate run it again.
- With `custom_input`, `expected` is null and the status of the result is `finished`.
- A result can also be `wrong_output`, `too_slow` (also when it uses too much memory) or `crashed`.
- Running does not save the answer. Keep using the answer API.
- The program reads from standard input and prints to standard output. A Java class must be called `Main`.
- After submitting, the hidden tests give the mark (`marked_by` is `tests`). The candidate never sees them. The team sees `code_result`: `passed`, `total`, each test, and a `note` by AI that does not count.

## In the frontend

The existing **Run the examples** button already waits for the result and shows errors. Still to build: a code editor, a box for the candidate's own input, and `code_result` on the answers page.
