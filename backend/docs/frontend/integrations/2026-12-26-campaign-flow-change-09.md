# Campaign flow: change 09, projects

- **Date:** 2026-12-26
- **Status:** implemented on `feat/run-all-rounds`; not merged or deployed. The four kits were built, and small projects were tested and opened at E2B with this code. The APIs, the worker and the AI request were not run
- **Changes:** [change 08](2026-12-26-campaign-flow-change-08.md)
- **Before use:** `alembic upgrade head`, then restart the API and the worker
- **Environment variables**, for the API and the worker: `E2B_API_KEY`, `E2B_KITS_READY`, `E2B_MAX_PREVIEWS`

A work task can now be a **project**: several files, a Run tests button and a live preview. Paths start with `/api/v1`.

| API | Permission | What it does |
|---|---|---|
| `GET /project-kits` (`list_project_kits`) | `campaigns.update` | The kits HR can choose, and `can_run` |
| `PUT /rounds/{step_id}/content` | `campaigns.update` | Work task: new `submit_as` value `project`, new `project`, new `criteria[].by_tests` |
| `POST /rounds/{step_id}/project/check` (`check_round_project`) | `campaigns.update` | 202. Checks the saved hidden tests with the saved solution |
| `GET /campaigns/{campaign_id}/rounds` | `campaigns.update` | New `checking_job` for each round |
| `GET /candidate/attempts/{attempt_id}/work-task` | Candidate session | New `project` (kit, starter files, `can_run`) and `work.project_files` |
| `PUT /candidate/attempts/{attempt_id}/work-task` | Candidate session | New `project_files`: every file, also the unchanged ones |
| `POST /candidate/attempts/{attempt_id}/project/tests` (`test_project`) | Candidate session | 202. Runs the visible tests of what is saved |
| `POST /candidate/attempts/{attempt_id}/project/preview` (`open_project_preview`) | Candidate session | 202. Opens or updates the preview of what is saved |
| `GET /candidate/attempts/{attempt_id}/project/runs/{run_id}` (`get_project_run`) | Candidate session | The result of both |
| `POST /applications/{application_id}/attempts/{attempt_id}/project/preview` (`open_submitted_project`) | `candidates.read` or `candidates.review` | 202. The team opens a submitted project |
| `GET /applications/{application_id}/attempts/{attempt_id}/project/runs/{run_id}` (`get_submitted_project_run`) | Same | Its result |
| `GET /applications/{application_id}/answers` | Same as before | New `work.project_files` and `project_result` |

| Kit | Includes |
|---|---|
| `frontend` | React, Vite, Vitest |
| `node` | Express, SQLite, Vitest |
| `python` | FastAPI, Django, SQLite, pytest |

`content.project` of a round:

```json
{
  "kit": "frontend",
  "starter_files": [{"path": "src/App.jsx", "content": "…"}],
  "hidden_tests": [{"path": "src/hidden.test.jsx", "content": "…"}],
  "solution": [],
  "test_count": null,
  "check_problems": []
}
```

`data` of a finished run. A preview has `url` and `expires_at` in place of `results`:

```json
{
  "id": "…", "status": "done", "message": "1 of 2 tests passed.",
  "results": [
    {"name": "starts at 0", "passed": true, "error": ""},
    {"name": "counts", "passed": false, "error": "…"}
  ],
  "output": "", "url": null, "expires_at": null
}
```

| Errors of the two candidate buttons | Meaning |
|---|---|
| 409 | Not a project, submitted, time over, nothing saved, the last run is not finished, or 300 runs are used |
| 503 | Projects cannot run right now, or too many previews are open. Show the message |

## Behaviour to know

- Save first, then test or preview: both use what is saved. Show `starter_files` while `work.project_files` is empty.
- Load a run every second while `status` is `running`.
- After a save, call the preview again. It usually keeps its `url`, and the page in the frame updates by itself. It closes 10 minutes after the last call, so call it again before `expires_at`.
- `url` null in a finished preview: the project did not start. Show `output`.
- Up to 40 files, 50,000 characters each and 300,000 together. Names have no spaces. Files of the kit, such as `package.json`, get 422.
- Never show `hidden_tests` and `solution` to a candidate. The candidate APIs do not return them.
- In the setup, `warnings` says when the hidden tests were not checked with a solution. Editing the kit, starter files, hidden tests or solution clears `test_count` and `check_problems`.
- **Check again** button: save, call `project/check`, follow the job with `GET /background-jobs/{job_id}`, then load the rounds again. A number in `test_count` means the tests are fine. Otherwise show `check_problems`. The approval stays. 409: no hidden tests or no solution saved, or the setup can no longer change. A job that fails with `setup_changed` means someone saved in the meantime: check again.

## In the frontend

Only the new language `cpp` was added. Still to build: the kit and file editor for HR, the candidate's screen (file list, editor, tests, preview frame), and the team's view of the files, `project_result` and the preview.
