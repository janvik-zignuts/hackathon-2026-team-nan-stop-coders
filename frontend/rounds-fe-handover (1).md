# Hiring rounds: frontend handover

Everything that was built for the rounds of a job, from the setup by HR to the final decision: the flow, what the frontend has to build, which files to create, and every API with its answer.

| | |
|---|---|
| **Date** | 2026-12-26 |
| **Backend** | Code complete on the branch `feat/run-all-rounds` (it has the latest `develop`). Not merged and not deployed yet. Static checks only: the APIs, the worker and the migrations have not been run |
| **Before you can call it** | The branch is deployed, the migrations have run, and the API and the worker are restarted |
| **Base path** | `<API_ORIGIN>/api/v1`. Every path in this file starts after it |
| **Live schema** | `/docs` on the running backend. It wins if it differs from this file |

## Contents

1. [The flow](#1-the-flow)
2. [Kinds of round](#2-kinds-of-round)
3. [Rules for every call](#3-rules-for-every-call)
4. [Do these first](#4-do-these-first)
5. [HR sets up a job](#5-hr-sets-up-a-job)
6. [The candidate takes the rounds](#6-the-candidate-takes-the-rounds)
7. [The team reviews and decides](#7-the-team-reviews-and-decides)
8. [Files to create and change](#8-files-to-create-and-change)
9. [What to build, in order](#9-what-to-build-in-order)
10. [Files made in the backend](#10-files-made-in-the-backend)
11. [Not possible yet](#11-not-possible-yet)
12. [All APIs](#12-all-apis)
13. [All types](#13-all-types)

## 1. The flow

```mermaid
flowchart TD
  A[HR adds a job] --> B[Skills: AI suggests, HR approves]
  B --> C[Rounds: AI suggests, HR changes and approves the plan]
  C --> D[Content: AI writes questions and tasks, HR approves each round]
  D --> E[HR finalises the job]
  E --> F[HR publishes the campaign]
  F --> G[Candidate applies: the setup is locked]
  G --> H[Candidate takes the round: test, interview or work task]
  H --> I[Hidden tests and AI suggest marks]
  I --> J[HR checks the marks and decides]
  J -->|Move forward| H
  J -->|Last round| K[Select or reject]
```

AI only suggests. A person approves every part, can change every mark, and makes every decision about a candidate.

| Word | Meaning |
|---|---|
| **Round** | One stage of a job. The API also calls it a `step`, so `step_id` is the ID of a round |
| **Attempt** | One try of a candidate at a round |
| **Scoring guide** | `criteria`: the lines that a work task is marked by. All `marks` together make 100 |
| **Kit** | A ready environment for a project, such as React with Vite |
| **Hidden tests** | Tests that run after submitting. The candidate never sees them |

## 2. Kinds of round

| `kind` | Label | The candidate | Marked by | Can be published |
|---|---|---|---|---|
| `test` | Online test | Answers choice, written, case and code questions | Answer key, hidden tests, AI | Yes |
| `interview` | AI interview | Talks or writes with AI interviewers | AI | Yes |
| `work_task` | Work task | Hands in text, files, a link, code or a project | Hidden tests, AI | Yes |
| `group_discussion` | Group discussion | Discusses a topic with others | | **No.** HR can only set it up |

- A job has **1 to 10 rounds**, in any order, and the same kind more than once. So identify a round by `id` and show its `name`. Never look for "the test" or "the interview" by kind.
- `roleplay` and `external` are removed. The proofs `handle_person` and `do_physically` of a skill too.
- `proof` of a skill is `know` (test), `explain` (interview) or `make` (work task).

## 3. Rules for every call

- **Answer:** always `{"status_code", "message", "data"}`. `message` is written for the user, so show it.
- **Login:** the pages of the team use the team login. The pages of the candidate use the candidate session, which has its own cookie.
- **`updated_at`:** send back the last value **as the exact string**. A JavaScript `Date` drops the microseconds and causes a 409. For rounds it is `campaign_updated_at` of `GET /campaigns/{campaign_id}/rounds`.
- **`?job_id=`:** send it with every `/campaigns/{campaign_id}/…` call about skills, rounds or questions. It can be left out only when the campaign has one job.
- **Never show text of candidates or AI as HTML.** Files of a project are shown as text in an editor, and the program only in the preview frame.

| Status | Meaning | Do this |
|---|---|---|
| 401 | Not logged in, or the session has ended | Login page. For a candidate: "Open your personal link again" |
| 403 | No permission | Show `message` |
| 404 | Not found in this organisation, or not of this candidate | Show "not found" |
| 409 | Not possible now | Show `message`. `data.needs_confirmation`: ask, then send again with `replace_edits=true` or `confirm: true`. `data.missing`: list what is missing |
| 413, 415 | File too large, or a wrong type | Show `message` at the file field |
| 422 | Something in the request is wrong | `data.errors[]` has `field` and `error` |
| 503 | A service is not available, such as the one that runs code | Show `message` and offer to try again. Saved work stays |

### Two ways to wait

| Work | Starts with | Ask again | Finished |
|---|---|---|---|
| AI writes, or checks hidden tests | 202 with `job_id` | `GET /background-jobs/{job_id}` every 3 seconds | `done` or `failed`. Then load the page's data again |
| Code or a project of a candidate runs | 202 with `id` of the run | The run itself, every second | `status` is `done` or `failed` |

A background job that is finished:

```json
{
  "status_code": 200,
  "message": "Background job fetched successfully.",
  "data": {
    "id": "00000007-1111-4111-8111-111111111111",
    "kind": "write_round",
    "subject_type": "campaign_step",
    "subject_id": "00000001-1111-4111-8111-111111111111",
    "status": "done",
    "error_code": "",
    "created_at": "2026-12-27T10:00:00.123456Z",
    "started_at": "2026-12-27T10:00:00.123456Z",
    "finished_at": "2026-12-27T11:00:00Z"
  }
}
```

When it fails, `error_code` says why. `setup_changed` means that someone changed the setup in the meantime: load again and retry. For all others show "AI could not finish this. Please try again."

## 4. Do these first

These are places in today's frontend that break or are wrong with the new backend.

| # | File in `frontend/src` | Problem | Change |
|---|---|---|---|
| 1 | `lib/candidateStage.ts` | `STAGES` and `stageDisplay` do not have `work_task` and `group_discussion`. **Candidate lists crash** when someone is in a work task | Add both after `interview` |
| 2 | `features/campaigns/components/setup/publishStep.tsx` and `types.ts` | A campaign can only be published when every active job is **finalised**. The frontend has no "Finalise" button. `FIX_STEPS` does not know the steps `rounds` and `review` | Build [5.6](#56-finalise-and-publish), and add both steps to `MissingItem` and `FIX_STEPS` |
| 3 | `features/campaigns/components/setup/stepsForm.tsx` | Knows only one test and one interview, and sends rounds without `id`. **Saving removes every other round with its content**, such as a work task or a second test | Replace it with the list of [5.2](#52-the-plan-of-rounds) |
| 4 | `features/campaigns/types.ts`, `display.ts` | `StepKind` and `RoundKind` are old, `roundLabels` has roleplay and external, `AskedBy` has three roles | One `StepKind` with the four kinds. `AskedBy`: `hr`, `technical`, `domain`, `manager`, `culture` |
| 5 | `features/candidatePortal/types.ts`, `display.ts` | `StepKind`, `NextStepCode`, `stepNames` and `InterviewerRole` are old | Add the kinds, the four new codes of [6.1](#61-the-page-of-the-candidate) and the two roles |
| 6 | `features/candidatePortal/components/session/attemptSection.tsx` | Every attempt that is not a test opens the interview room | Choose by `kind`: test, interview or work task |
| 7 | `features/campaigns/components/decisionPanel.tsx` | `templateFor` returns `test_open` for everything that is not an interview, so the preview shows the wrong email | `work_task` → `work_task_open`, `group_discussion` → `discussion_next`. Add both to `MessageTemplate` |
| 8 | `features/campaigns/components/profile/windowPanel.tsx` | Only looks at `stage === 'interview'` | A job can have two interviews. Compare `step_id` of the interview time with `current_step.id` |
| 9 | `components/screenCover.tsx` | Its own `StepKind` has two kinds | Add `work_task` |

## 5. HR sets up a job

All APIs here need `campaigns.update`. `GET /campaigns/{campaign_id}/rounds` has everything for these screens. Load it again after every AI job. Every save returns the same shape, so you can put the answer straight into the cache.

| # | Screen | Ask AI | Save | Approve |
|---|---|---|---|---|
| 1 | Skills | `POST /campaigns/{campaign_id}/suggestions` | `PUT /campaigns/{campaign_id}/skills` | `POST /campaigns/{campaign_id}/approvals/skills` |
| 2 | Plan of rounds | `POST /campaigns/{campaign_id}/rounds/suggestions` | `PUT /campaigns/{campaign_id}/steps` | `POST /campaigns/{campaign_id}/approvals/steps` |
| 3 | Content of each round | All empty ones: `POST /campaigns/{campaign_id}/rounds/content/suggestions`. One: `POST /rounds/{step_id}/suggestions` | Depends on the kind | `POST /rounds/{step_id}/approval` |
| 4 | Finalise | | | `POST /campaigns/{campaign_id}/finalisation` |

To change an approved part again, call the same path with `DELETE`. Each part needs the one before it. HR can also do everything without AI.

### 5.1 Load the rounds

`GET /campaigns/{campaign_id}/rounds?job_id=`

```json
{
  "status_code": 200,
  "message": "Rounds fetched successfully.",
  "data": {
    "job_id": "00000008-1111-4111-8111-111111111111",
    "rounds": [
      {
        "id": "00000001-1111-4111-8111-111111111111",
        "kind": "work_task",
        "name": "Build a counter",
        "reason": "The job needs React work.",
        "skill_ids": [
          "00000002-1111-4111-8111-111111111111",
          "00000009-1111-4111-8111-111111111111"
        ],
        "topics": [
          "React state"
        ],
        "approved_at": null,
        "position": 1,
        "minutes": 60,
        "weight": 50,
        "pass_mark": 50,
        "monitoring": "screen",
        "interview_setup": null,
        "notice_version": 1,
        "content": {
          "kind": "work_task",
          "brief": "Build a small counter.",
          "attachments": [
            {
              "id": "00000005-1111-4111-8111-111111111111",
              "filename": "logo.png",
              "mime_type": "image/png",
              "size": 20480
            }
          ],
          "submit_as": [
            "project"
          ],
          "file_types": [],
          "project": {
            "kit": "frontend",
            "starter_files": [
              {
                "path": "src/App.jsx",
                "content": "export default function App() { return null }"
              }
            ],
            "hidden_tests": [
              {
                "path": "src/hidden.test.jsx",
                "content": "…"
              }
            ],
            "solution": [
              {
                "path": "src/App.jsx",
                "content": "…"
              }
            ],
            "test_count": 5,
            "check_problems": []
          },
          "criteria": [
            {
              "skill_id": "00000002-1111-4111-8111-111111111111",
              "text": "The counter works",
              "marks": 60,
              "by_tests": true
            },
            {
              "skill_id": "00000009-1111-4111-8111-111111111111",
              "text": "The code is easy to read",
              "marks": 40,
              "by_tests": false
            }
          ]
        },
        "test_questions": [],
        "interview_questions": [],
        "has_edits": false,
        "problems": [],
        "warnings": [],
        "can_run": true,
        "writing_job": {
          "id": "00000007-1111-4111-8111-111111111111",
          "kind": "write_round",
          "subject_type": "campaign_step",
          "subject_id": "00000001-1111-4111-8111-111111111111",
          "status": "done",
          "error_code": "",
          "created_at": "2026-12-27T10:00:00.123456Z",
          "started_at": "2026-12-27T10:00:00.123456Z",
          "finished_at": "2026-12-27T11:00:00Z"
        },
        "checking_job": null
      }
    ],
    "skills_approved": true,
    "rounds_approved": true,
    "plan_problems": [],
    "plan_has_edits": false,
    "plan_job": null,
    "missing": [
      {
        "step": "questions",
        "job_id": "00000008-1111-4111-8111-111111111111",
        "text": "Approve “Build a counter”"
      }
    ],
    "publish_problems": [],
    "finalised_at": null,
    "is_locked": false,
    "campaign_updated_at": "2026-12-27T10:00:00.123456Z"
  }
}
```

| Field | Show |
|---|---|
| `problems` | What to fix. It blocks the approval |
| `warnings` | Worth a look, in a softer style. It never blocks |
| `can_run` | False: "Candidates cannot take this round yet" |
| `writing_job` | Follow it while it is `queued` or `running`. Show "AI is writing…" on this round only |
| `has_edits`, `plan_has_edits` | Ask before AI replaces it |
| `missing` | Blocks finalising |
| `publish_problems` | Blocks publishing, not finalising |
| `is_locked` | Someone applied or was invited: everything is read only, for good. Offer "Duplicate job" |

### 5.2 The plan of rounds

A list with "Add a round", drag to order, and for each round: kind, name, skills, topics, minutes, share and pass mark.

`PUT /campaigns/{campaign_id}/steps?job_id=`

```json
{
  "updated_at": "2026-12-27T10:00:00.123456Z",
  "steps": [
    {
      "id": "00000040-1111-4111-8111-111111111111",
      "kind": "test",
      "name": "Basics",
      "skill_ids": [
        "00000002-1111-4111-8111-111111111111"
      ],
      "topics": [
        "React"
      ],
      "minutes": 30,
      "weight": 30,
      "pass_mark": 50
    },
    {
      "id": null,
      "kind": "work_task",
      "name": "Build a counter",
      "skill_ids": [
        "00000002-1111-4111-8111-111111111111"
      ],
      "topics": [],
      "minutes": 60,
      "weight": 40,
      "pass_mark": 50
    },
    {
      "id": "00000041-1111-4111-8111-111111111111",
      "kind": "interview",
      "name": "Final interview",
      "skill_ids": [
        "00000009-1111-4111-8111-111111111111"
      ],
      "topics": [],
      "minutes": 30,
      "weight": 30,
      "pass_mark": 50
    }
  ]
}
```

- Send the **full list in order**, and always the `id` of a saved round. A round that is not in the list is removed with its content.
- Changing `kind` removes the content of the round. Ask first.
- The shares (`weight`) make 100. `minutes` is 5 to 90.
- The answer is the whole campaign. Load the rounds again after it.

**"Another kind of round":** HR types what they want, such as "Figma test". `POST /campaigns/{campaign_id}/round-requests` `{"request": "Figma test"}` answers 202. Then ask `GET /round-requests/{job_id}` until it is `done`:

```json
{
  "status_code": 200,
  "message": "Request fetched successfully.",
  "data": {
    "job_id": "00000007-1111-4111-8111-111111111111",
    "status": "done",
    "error_code": "",
    "request": "Figma test",
    "options": [
      {
        "kind": "work_task",
        "name": "Figma test",
        "reason": "The candidate designs a screen and shares the link. It cannot watch them while they design.",
        "skill_ids": [
          "00000002-1111-4111-8111-111111111111"
        ]
      }
    ]
  }
}
```

Show `name` and `reason` with an "Add this round" button. The reason also says what the round cannot check. Add it with `PUT …/steps`.

### 5.3 Test and interview

| Kind | APIs |
|---|---|
| Test | `POST /campaigns/{campaign_id}/test-questions`, `PATCH` and `DELETE /test-questions/{question_id}` |
| Interview | `PUT /rounds/{step_id}/interview-setup`, `POST /campaigns/{campaign_id}/interview-questions`, `PATCH` and `DELETE /interview-questions/{question_id}` |
| A new version of one question by AI | `POST /rounds/{step_id}/questions/{question_id}/suggestions` |

- **New:** send `step_id` when you add a question, because a job can have two tests. The types show where.
- Code questions now also offer C++ (`cpp`). They really run now, so the hidden tests must be right.
- Choose the interviewers before AI writes the questions. `interview-setup` replaces the whole setup, so send every field each time.

### 5.4 Work task

`PUT /rounds/{step_id}/content`

```json
{
  "updated_at": "2026-12-27T10:00:00.123456Z",
  "content": {
    "kind": "work_task",
    "brief": "Build a small counter.",
    "attachments": [
      {
        "id": "00000005-1111-4111-8111-111111111111",
        "filename": "logo.png",
        "mime_type": "image/png",
        "size": 20480
      }
    ],
    "submit_as": [
      "project"
    ],
    "file_types": [],
    "project": {
      "kit": "frontend",
      "starter_files": [
        {
          "path": "src/App.jsx",
          "content": "export default function App() { return null }"
        }
      ],
      "hidden_tests": [
        {
          "path": "src/hidden.test.jsx",
          "content": "…"
        }
      ],
      "solution": [
        {
          "path": "src/App.jsx",
          "content": "…"
        }
      ],
      "test_count": 5,
      "check_problems": []
    },
    "criteria": [
      {
        "skill_id": "00000002-1111-4111-8111-111111111111",
        "text": "The counter works",
        "marks": 60,
        "by_tests": true
      },
      {
        "skill_id": "00000009-1111-4111-8111-111111111111",
        "text": "The code is easy to read",
        "marks": 40,
        "by_tests": false
      }
    ]
  }
}
```

| Field | Form |
|---|---|
| `brief` | Large text field, up to 5,000 characters |
| `submit_as` | Checkboxes: `text`, `file`, `link`, `code`, `project`. Any one is enough for the candidate. AI uses `project` alone |
| `file_types` | Only with `file`: `pdf`, `image`, `document`, `sheet` |
| `attachments` | Up to 5 files for the candidate. Only `id` counts when saving |
| `criteria` | Up to 10 lines: skill, what to look for, marks. All marks make 100 |
| `criteria[].by_tests` | Only for a project: "The hidden tests give this mark" |
| `project` | Only with `project`, see below |

**Attachments.** Upload with `POST /files` as `multipart/form-data`: `kind=task_file` and `file`. PDF, DOCX, XLSX, CSV, PNG, JPG or WEBP, up to 10 MB. Put the `id` in `attachments` and save the content. Add the files **before** AI writes the task, so that the brief explains them. Open one with `GET /files/{file_id}/link`.

```json
{
  "status_code": 201,
  "message": "File uploaded successfully.",
  "data": {
    "id": "00000005-1111-4111-8111-111111111111",
    "kind": "task_file",
    "filename": "logo.png",
    "mime_type": "image/png",
    "size": 20480,
    "created_at": "2026-12-27T10:00:00.123456Z"
  }
}
```

**Project.** Load the kits with `GET /project-kits`. When `can_run` is false, do not offer `project`.

```json
{
  "status_code": 200,
  "message": "Kits fetched successfully.",
  "data": {
    "items": [
      {
        "kit": "frontend",
        "name": "Frontend",
        "includes": "React, Vite and Vitest",
        "rules": "`src/App.jsx` has the page as its default export. …"
      }
    ],
    "can_run": true
  }
}
```

The form of a project needs a kit choice and a small file editor with three tabs:

| Tab | Field | The candidate sees it |
|---|---|---|
| Starter files | `starter_files` | Yes |
| Hidden tests | `hidden_tests` | Never |
| Solution | `solution` | Never |

- Up to 40 files (10 for hidden tests), 50,000 characters each and 300,000 together. Paths have no spaces. Files of the kit, such as `package.json`, get 422.
- **Check again** button: save, then `POST /rounds/{step_id}/project/check` (202). Follow the job, then load the rounds again. A number in `test_count`: "5 hidden tests are fine". Text in `check_problems`: show it. Both are set by the server.
- `warnings` says when the hidden tests were not checked with a solution. A wrong test lowers the marks of everyone, so make this visible.

### 5.5 Group discussion

HR can prepare it, but the job cannot be published with it yet. Show the text of `publish_problems`: "Group discussion is not available for candidates yet".

`PUT /rounds/{step_id}/content`

```json
{
  "updated_at": "2026-12-27T10:00:00.123456Z",
  "content": {
    "kind": "group_discussion",
    "topic": "Should a shop spend more on ads or on better service?",
    "background": "Sales of a small shop went down this year. Agree on one plan.",
    "min_people": 4,
    "max_people": 8,
    "criteria": [
      {
        "skill_id": "00000002-1111-4111-8111-111111111111",
        "text": "Answers what others said",
        "marks": 100,
        "by_tests": false
      }
    ]
  }
}
```

"Choose a topic" loads `GET /discussion-topics`. Copy `title` into `topic` and `description` into `background`. `description` can be empty: then HR writes the background.

```json
{
  "status_code": 200,
  "message": "Discussion topics fetched successfully.",
  "data": {
    "items": [
      {
        "id": "00000050-1111-4111-8111-111111111111",
        "title": "Should every job allow remote work?",
        "description": "",
        "field": null,
        "level": "medium",
        "minutes": 15,
        "created_at": "2026-12-27T10:00:00.123456Z"
      }
    ],
    "total": 1,
    "page": 1,
    "page_size": 20
  }
}
```

Groups are 3 to 12 people. The length is `minutes` of the round. AI can write the content like in any other round.

### 5.6 Finalise and publish

1. Every round shows "Approved" (`approved_at`). `missing` is empty.
2. "Finalise job": `POST /campaigns/{campaign_id}/finalisation?job_id=` with `{"updated_at": "…"}`. The answer has the shape of 5.1. Now the job is read only. `DELETE` opens it again until people can apply.
3. "Publish": `POST /campaigns/{campaign_id}/publish`. 409 with `data.missing` lists what is left.

| `missing[].step` | Screen that fixes it |
|---|---|
| `job` | Details and jobs |
| `suggestions` | Skills |
| `rounds` | Plan of rounds |
| `questions` | Content of the round |
| `review` | Finalise |

## 6. The candidate takes the rounds

```mermaid
flowchart LR
  A[Candidate page] --> B[Notice of the round]
  B --> C[Start: the clock runs]
  C --> D{kind}
  D -->|test| E[Test room]
  D -->|interview| F[Interview room]
  D -->|work_task| G[Work task room: new]
  E --> H[Submit]
  F --> H
  G --> H
  H --> I[Explain warnings]
  I --> A
```

### 6.1 The page of the candidate

`GET /candidate/me` has `next_step`. `heading`, `text` and `button` are ready to show:

```json
{
  "code": "work_task_open",
  "heading": "Do your work task",
  "text": "You read what is needed and hand in your result. The clock starts when you open the task.",
  "button": "Get ready",
  "step_id": "00000001-1111-4111-8111-111111111111",
  "attempt_id": null,
  "opens_at": null,
  "closes_at": null,
  "time_zone": null,
  "meeting_url": null,
  "can_ask_for_time": false,
  "time_requested": false
}
```

| New `code` | Button opens |
|---|---|
| `work_task_open` | The notice page of `step_id` |
| `work_task_in_progress` | The attempt `attempt_id` |
| `discussion_next` | No button |
| `discussion_in_progress` | For later |

`progress[]` now has the `name` of each round. Show it, because two rounds can have the same kind.

### 6.2 Start and submit

| # | Step | API |
|---|---|---|
| 1 | Show the notice | `GET /candidate/steps/{step_id}/notice` |
| 2 | Accept it | `POST /candidate/steps/{step_id}/notice` `{"version": 1}` |
| 3 | Start. A second call returns the running attempt | `POST /candidate/steps/{step_id}/attempts` `{"mode": "text"}` |
| 4 | Work | Depends on the kind |
| 5 | Submit | `POST /candidate/attempts/{attempt_id}/submit` |
| 6 | When `warnings_to_explain` is above 0 | `POST /candidate/attempts/{attempt_id}/explanations` |

```json
{
  "status_code": 201,
  "message": "Step started.",
  "data": {
    "id": "00000003-1111-4111-8111-111111111111",
    "step_id": "00000001-1111-4111-8111-111111111111",
    "kind": "work_task",
    "number": 1,
    "state": "open",
    "mode": "text",
    "monitoring": "screen",
    "started_at": "2026-12-27T10:00:00.123456Z",
    "deadline_at": "2026-12-27T11:00:00Z",
    "server_now": "2026-12-27T10:00:00.123456Z",
    "submitted_at": null
  }
}
```

- Count down to `deadline_at` with the difference between `server_now` and the clock of the computer.
- The clock of a test and a work task never pauses. At the end the server submits what is saved.
- Only the interview needs the heartbeat every 10 seconds.
- Send warnings such as "left the page" in every kind of round. The existing hooks do it.

### 6.3 Test

`GET /candidate/attempts/{attempt_id}` as before.

- Everyone gets the same questions in their own order, and the options are mixed too. **Show them in the order of the API**, and send the index of the option as it is shown.
- **Run the examples** really runs the code now. The current button already waits for the result.
- Still to build: a box for the candidate's own input (`custom_input`). C++ is already in the language list.

`POST /candidate/attempts/{attempt_id}/run`

```json
{
  "question_id": "00000030-1111-4111-8111-111111111111",
  "language": "python",
  "code": "print(1)",
  "custom_input": null
}
```

`GET /candidate/attempts/{attempt_id}/runs/{run_id}` when it is finished:

```json
{
  "status_code": 200,
  "message": "Run fetched successfully.",
  "data": {
    "id": "00000006-1111-4111-8111-111111111111",
    "question_id": "00000030-1111-4111-8111-111111111111",
    "status": "done",
    "message": "1 of 2 examples passed.",
    "compile_error": "",
    "results": [
      {
        "input": "1 2",
        "expected": "3",
        "output": "3\n",
        "error": "",
        "status": "passed",
        "passed": true
      },
      {
        "input": "5 5",
        "expected": "10",
        "output": "55\n",
        "error": "",
        "status": "wrong_output",
        "passed": false
      }
    ]
  }
}
```

| `status` of a result | Text |
|---|---|
| `passed` | Passed |
| `wrong_output` | Wrong output |
| `too_slow` | Too slow, or it used too much memory |
| `crashed` | The program stopped with an error |
| `finished` | Own input: there is no expected output |

A program reads from standard input and prints to standard output. A Java class is called `Main`. One run at a time, and 200 for one test. **Running does not save the answer.**

### 6.4 Work task

New room. `GET /candidate/attempts/{attempt_id}/work-task`

```json
{
  "status_code": 200,
  "message": "Work task fetched successfully.",
  "data": {
    "attempt_id": "00000003-1111-4111-8111-111111111111",
    "state": "open",
    "brief": "Build a small counter.",
    "submit_as": [
      "project"
    ],
    "file_types": [],
    "accepted_extensions": [],
    "project": {
      "kit": {
        "kit": "frontend",
        "name": "Frontend",
        "includes": "React, Vite and Vitest",
        "rules": "`src/App.jsx` has the page as its default export. …"
      },
      "starter_files": [
        {
          "path": "src/App.jsx",
          "content": "export default function App() { return null }"
        }
      ],
      "can_run": true
    },
    "attachments": [
      {
        "id": "00000005-1111-4111-8111-111111111111",
        "filename": "logo.png",
        "mime_type": "image/png",
        "size": 20480
      }
    ],
    "max_files": 5,
    "work": {
      "text": "",
      "link": "",
      "language": "",
      "code": "",
      "files": [],
      "project_files": [],
      "saved_at": null
    },
    "server_now": "2026-12-27T10:00:00.123456Z",
    "deadline_at": "2026-12-27T11:00:00Z"
  }
}
```

| `submit_as` has | Show | Save |
|---|---|---|
| `text` | Text area, up to 10,000 characters | `text` |
| `link` | Address field, `https://` only | `link` |
| `code` | Language and code field. This code is only read, not run | `language`, `code` |
| `file` | File picker with `accepted_extensions`, up to 5 files of 10 MB | Own API, see below |
| `project` | File list, editor, "Run tests" and preview | `project_files` |

**Save** a few seconds after typing stops, and before submitting: `PUT /candidate/attempts/{attempt_id}/work-task`

```json
{
  "text": "My notes.",
  "link": "https://www.figma.com/design/abc",
  "language": null,
  "code": "",
  "project_files": []
}
```

It **replaces everything** that was written, so send all fields that this task has. Answer:

```json
{
  "status_code": 200,
  "message": "Your work is saved.",
  "data": {
    "saved_at": "2026-12-27T10:00:00.123456Z"
  }
}
```

**Files:** `POST /candidate/attempts/{attempt_id}/work-files` with the field `file`, and `DELETE /candidate/attempts/{attempt_id}/work-files/{file_id}`. They are saved at once.

```json
{
  "status_code": 201,
  "message": "File uploaded successfully.",
  "data": {
    "id": "00000005-1111-4111-8111-111111111111",
    "filename": "report.xlsx",
    "mime_type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "size": 18200
  }
}
```

**Files from HR:** list `attachments`. On every click ask for a new link with `GET /candidate/attempts/{attempt_id}/attachments/{file_id}/link`. It works for 5 minutes.

```json
{
  "status_code": 200,
  "message": "Download link created successfully.",
  "data": {
    "url": "https://…",
    "expires_at": "2026-12-27T11:00:00Z"
  }
}
```

### 6.5 Project

A project is a work task where `project` is not null. Show `project.starter_files` while `work.project_files` is empty.

```text
┌───────────┬──────────────────────┬──────────────────┐
│ Files     │ Editor               │ Preview (iframe) │
│ + New     │                      │                  │
│           ├──────────────────────┤                  │
│           │ Run tests · Results  │                  │
└───────────┴──────────────────────┴──────────────────┘
```

| # | Step | API |
|---|---|---|
| 1 | Save every file, also the unchanged ones | `PUT …/work-task` with `project_files` |
| 2 | "Run tests": the visible tests of what is saved | `POST …/project/tests` |
| 3 | "Open preview", and again after a save | `POST …/project/preview` |
| 4 | Every second until it is not `running` | `GET …/project/runs/{run_id}` |

Tests finished:

```json
{
  "status_code": 200,
  "message": "Run fetched successfully.",
  "data": {
    "id": "00000006-1111-4111-8111-111111111111",
    "status": "done",
    "message": "1 of 2 tests passed.",
    "results": [
      {
        "name": "starts at 0",
        "passed": true,
        "error": ""
      },
      {
        "name": "counts",
        "passed": false,
        "error": "expected 1, got 0"
      }
    ],
    "output": "",
    "url": null,
    "expires_at": null
  }
}
```

Preview open:

```json
{
  "status_code": 200,
  "message": "Run fetched successfully.",
  "data": {
    "id": "00000006-1111-4111-8111-111111111111",
    "status": "done",
    "message": "The project is running.",
    "results": [],
    "output": "",
    "url": "https://5173-example.e2b.app",
    "expires_at": "2026-12-27T11:00:00Z"
  }
}
```

- Always **save first**. Both buttons use what is saved.
- Call the preview again after a save: it usually keeps its `url`, and the page in the frame updates by itself. It closes 10 minutes after the last call, so call it again before `expires_at`.
- `url` is null in a finished preview: the project did not start. Show `output`.
- `project.can_run` is false: hide both buttons. The candidate can still write and submit.
- 409: nothing saved, the last run is not finished, or all 300 runs are used. 503: cannot run now, or too many previews are open. Show `message`.
- Allow the frame in the content security policy of the app: `https://*.e2b.app`.

## 7. The team reviews and decides

### 7.1 Where someone is

Lists and `GET /applications/{application_id}` now have `current_step` `{id, kind, name}`, or null. `stage` is only the kind. Show `current_step.name`, such as "Second interview".

### 7.2 Answers and marks

`GET /applications/{application_id}/answers`. For a work task:

```json
{
  "status_code": 200,
  "message": "Answers fetched successfully.",
  "data": {
    "marks_hidden": false,
    "attempts": [
      {
        "attempt": {
          "id": "00000003-1111-4111-8111-111111111111",
          "step_id": "00000001-1111-4111-8111-111111111111",
          "step_kind": "work_task",
          "number": 1,
          "state": "submitted",
          "mode": "text",
          "started_at": "2026-12-27T10:00:00.123456Z",
          "deadline_at": "2026-12-27T11:00:00Z",
          "submitted_at": "2026-12-27T11:00:00Z",
          "submitted_by": "candidate",
          "counted": true
        },
        "test_answers": [],
        "turns": [],
        "skills_not_reached": [],
        "not_asked": [],
        "criteria": [
          {
            "criterion": 0,
            "skill_id": "00000002-1111-4111-8111-111111111111",
            "text": "The counter works",
            "marks": 60,
            "mark": {
              "id": "00000020-1111-4111-8111-111111111111",
              "score": 80,
              "marked_by": "tests",
              "is_ai_suggestion": false,
              "reason": "",
              "quote": "",
              "covered_points": null,
              "missed_points": null,
              "first_score": null,
              "first_marked_by": null,
              "changed_by": null,
              "changed_at": null
            }
          },
          {
            "criterion": 1,
            "skill_id": "00000009-1111-4111-8111-111111111111",
            "text": "The code is easy to read",
            "marks": 40,
            "mark": {
              "id": "00000021-1111-4111-8111-111111111111",
              "score": 70,
              "marked_by": "ai",
              "is_ai_suggestion": true,
              "reason": "Clear names and small functions.",
              "quote": "function increase()",
              "covered_points": null,
              "missed_points": null,
              "first_score": null,
              "first_marked_by": null,
              "changed_by": null,
              "changed_at": null
            }
          }
        ],
        "work": {
          "text": "",
          "link": "",
          "language": "",
          "code": "",
          "files": [],
          "project_files": [
            {
              "path": "src/App.jsx",
              "content": "…"
            }
          ],
          "saved_at": "2026-12-27T11:00:00Z"
        },
        "project_result": {
          "passed": 4,
          "total": 5,
          "tests": [
            {
              "name": "starts at 0",
              "passed": true,
              "error": ""
            },
            {
              "name": "counts",
              "passed": false,
              "error": "expected 1, got 0"
            }
          ],
          "output": ""
        }
      }
    ]
  }
}
```

| Part | Show |
|---|---|
| `criteria[]` | The scoring guide: line, marks, score, reason and quote |
| `mark.marked_by` | `tests`: "Hidden tests". `ai`: "AI suggestion". `key`: "Answer key". `person`: name in `changed_by` |
| `mark.score` null | "A person has to mark this" |
| `mark.reason` starts with `Picture 1:` | The mark comes from that picture, so there is no quote. Pictures are counted in the order of `work.files` |
| `work` | Text, link, code and files. Open the link in a new tab. A file: `GET /applications/{application_id}/work-files/{file_id}/link` |
| `work.project_files` | Read-only file list and editor |
| `project_result` | "4 of 5 hidden tests passed", and each test |
| "Open the program" | `POST /applications/{application_id}/attempts/{attempt_id}/project/preview`, then its run every second. Same shape as [6.5](#65-project) |

A code answer of a test (one item of `test_answers`):

```json
{
  "question_id": "00000030-1111-4111-8111-111111111111",
  "type": "code",
  "skill_id": "00000002-1111-4111-8111-111111111111",
  "body": "Add two numbers.",
  "shown_number": 3,
  "marks": 20,
  "options": [],
  "correct_option": null,
  "expected_points": [],
  "answer": {
    "language": "python",
    "code": "print(sum(map(int, input().split())))"
  },
  "saved_at": "2026-12-27T11:00:00Z",
  "mark": {
    "id": "00000022-1111-4111-8111-111111111111",
    "score": 75,
    "marked_by": "tests",
    "is_ai_suggestion": false,
    "reason": "",
    "quote": "",
    "covered_points": null,
    "missed_points": null,
    "first_score": null,
    "first_marked_by": null,
    "changed_by": null,
    "changed_at": null
  },
  "code_result": {
    "passed": 3,
    "total": 4,
    "compile_error": "",
    "note": "Short and clear. AI wrote this, it does not change the mark.",
    "tests": []
  }
}
```

- `shown_number` is the number of the question for this person. "Question 3" in a warning means `shown_number` 3.
- Change any mark: `PATCH /marks/{mark_id}` (`candidates.update`). Then load the candidate again, because the scores are calculated when read.
- `marks_hidden` true: the interviewer rates first. Hide all marks and `project_result`.

### 7.3 Decide

`POST /applications/{application_id}/decisions` (`reports.decide`), as before: `move_forward`, `hold`, `end_hold`, `select` or `reject`.

- `move_forward` opens the next round, whatever its kind. `allowed.next_step` says which. `window` is needed only when it is an interview.
- The email of each kind is sent by the backend. Preview it with `POST /applications/{application_id}/message-preview`.
- Moving several people at once works only when all of them wait for the same round.

### 7.4 Results of a campaign

`GET /analytics/campaigns/{campaign_id}` now has `rounds[]`: every round of every job, with its name. Use it for the results table. `steps[]` still adds up each kind. In the CSV export, a second round of a kind has its own column, such as `test_2_score`.

## 8. Files to create and change

Paths start with `frontend/src`. Names follow the `frontend-architecture` rules: features do not import each other, so the file editor that both sides need is a shared component. The names are proposals.

### Create

| File | What it does |
|---|---|
| **Shared** | |
| `lib/roundKind.ts` | `StepKind`, labels and icons of the four kinds, for all features |
| `lib/projectFiles.ts` | Types of project files, size limits, check of a path |
| `components/fileEditor.tsx` | File list, tabs and text editor. Can be read only |
| `components/projectPreview.tsx` | The frame, "Opening…", `output` when it did not start |
| `components/testResultList.tsx` | List of tests: passed or not, with the error |
| **Setup, in `features/campaigns`** | |
| `api/roundsService.ts` | One function for each API of rounds, projects, files and topics |
| `api/roundsQueries.ts` | Query keys and options: rounds, kits, topics, round request |
| `api/hooks/useRounds.ts` | Load the rounds. Also follow the AI jobs that are running |
| `api/hooks/useSuggestRounds.ts`, `useSuggestContent.ts`, `useSuggestQuestion.ts` | Ask AI, with "Replace your changes?" |
| `api/hooks/useSaveRoundContent.ts`, `useSaveInterviewSetup.ts` | Save |
| `api/hooks/useApproveRound.ts`, `useFinaliseJob.ts` | Approve and finalise, and open again |
| `api/hooks/useRequestRound.ts` | "Another kind of round" |
| `api/hooks/useProjectKits.ts`, `useCheckProject.ts` | Kits, and "Check again" |
| `api/hooks/useUploadTaskFile.ts`, `useDiscussionTopics.ts` | Attachments and topics |
| `components/setup/roundsStep.tsx` | Replaces `stepsForm.tsx`: the list of rounds |
| `components/setup/roundCard.tsx`, `roundForm.tsx` | One round, and its form |
| `components/setup/requestRoundDialog.tsx` | "Another kind of round" |
| `components/setup/roundContentSection.tsx` | Content of one round by its kind, with problems, warnings and "Approve" |
| `components/setup/interviewSetupForm.tsx` | Interviewers and the share of resume questions |
| `components/setup/workTaskForm.tsx` | Brief, ways to hand in, attachments |
| `components/setup/criteriaFields.tsx` | The scoring guide. Also used by the group discussion |
| `components/setup/projectForm.tsx` | Kit, three file tabs, "Check again" |
| `components/setup/discussionContentForm.tsx`, `topicPicker.tsx` | Group discussion |
| `components/setup/finaliseStep.tsx` | What is missing, and "Finalise job" |
| **Candidate, in `features/candidatePortal`** | |
| `api/workTaskService.ts`, `api/workTaskQueries.ts` | Work task and project APIs |
| `api/hooks/useWorkTask.ts`, `useSaveWork.ts` | Load, and save after typing stops |
| `api/hooks/useWorkFiles.ts`, `useAttachmentLink.ts` | Own files, and files from HR |
| `api/hooks/useProjectRun.ts` | Start tests or the preview, and wait like `useRunCode.ts` |
| `components/session/workTaskRoom.tsx` | The room: clock, brief, attachments, submit |
| `components/session/workFields.tsx`, `workFiles.tsx` | Text, link, code and files |
| `components/session/projectRoom.tsx` | Files, editor, tests and preview |
| **Review, in `features/campaigns`** | |
| `components/profile/criteriaMarks.tsx` | The scoring guide with marks, and "Change mark" |
| `components/profile/workResult.tsx` | What was handed in |
| `components/profile/projectResult.tsx`, `codeResult.tsx` | Hidden tests, and "Open the program" |
| `api/hooks/useSubmittedProject.ts`, `useWorkFileLink.ts` | Preview and download for the team |

No new page is needed. The setup stays on `/campaigns/[campaignId]`, and the candidate on `/candidate/steps/[stepId]` and `/candidate/attempts/[attemptId]`.

### Change

| File | Change |
|---|---|
| The nine places of [section 4](#4-do-these-first) | See there |
| `lib/api/urls.ts` | Add the groups `ROUNDS`, `PROJECTS`, `FILES` and `DISCUSSION_TOPICS`, and the new parts of an attempt and an application |
| `features/campaigns/searchParams.ts`, `components/setup/setupSection.tsx` | Setup steps: details, skills, **rounds**, content, **finalise**, publish |
| `features/campaigns/components/setup/questionsStep.tsx` | Group the questions by round, and send `step_id` for a new one |
| `features/campaigns/components/setup/testQuestionForm.tsx` | Code questions with C++ |
| `features/campaigns/components/profile/answersPanel.tsx` | Show `criteria`, `work`, `project_result`, `code_result` and `shown_number` |
| `features/campaigns/components/profile/stepsPanel.tsx`, `applicationList.tsx` | `name` of the round, `current_step` |
| `features/campaigns/components/campaignResultsView.tsx` | Use `rounds[]` |
| `features/candidatePortal/components/candidatePageSection.tsx` | New codes, and `name` in the progress |
| `features/candidatePortal/components/session/stepStartSection.tsx` | Text for a work task |
| `features/candidatePortal/components/session/codeAnswer.tsx` | Own input, and the five states of a result |
| `features/candidatePortal/components/session/finishedStep.tsx` | Text after a work task |
| `next.config.ts` or where the content security policy is set | `frame-src https://*.e2b.app`, if a policy is set |

There is no code editor in `package.json` yet. A text area works for the first version. CodeMirror 6 is a small option later.

## 9. What to build, in order

| # | Part | Section | Why now |
|---|---|---|---|
| 1 | The nine fixes | [4](#4-do-these-first) | Pages crash without them |
| 2 | Plan of rounds, content of test and interview, finalise | [5.1](#51-load-the-rounds) to [5.3](#53-test-and-interview), [5.6](#56-finalise-and-publish) | Nothing can be published without it |
| 3 | Work task without a project: setup, room, answers | [5.4](#54-work-task), [6.4](#64-work-task), [7.2](#72-answers-and-marks) | AI can suggest this round |
| 4 | Code: own input, `code_result` | [6.3](#63-test), [7.2](#72-answers-and-marks) | |
| 5 | Project: setup, room, review | [5.4](#54-work-task), [6.5](#65-project), [7.2](#72-answers-and-marks) | Largest part |
| 6 | Group discussion setup | [5.5](#55-group-discussion) | Cannot be published yet |

Until parts 3 and 5 are ready, do not offer `work_task` or `project` in the forms. AI can still suggest a work task, so HR has to change its kind.

## 10. Files made in the backend

For reference. Paths start with `backend`.

| Path | What it does |
|---|---|
| `src/work_tasks/` | Work task: read, save, files, attachments, reading Excel and pictures |
| `src/code_runs/` | Runs code answers with the examples and the hidden tests |
| `src/projects/` | Kits, tests and live preview of projects |
| `src/e2b/` | The service that runs programs of candidates in a closed sandbox |
| `scripts/build_code_kits.py`, `scripts/kits/` | Builds the kits. Already done |
| `src/rounds/`, `src/campaigns/`, `src/attempts/`, `src/reports/`, `src/reviews/`, `src/candidate_portal/` | Changed: several rounds of any kind, scoring guide, decisions |
| `src/discussion_topics/` | Changed: HR can read the topics |
| `docs/frontend/integrations/2026-12-26-campaign-flow-change-07.md` to `…-12.md` | One note for each change |

| Migration | What it does |
|---|---|
| `a4d9c2f7e681` | Several rounds of any kind, work tasks |
| `b7f3e1a9c542` | Runs of code |
| `c8a4f2b6d713` | Projects |
| `d2e9b7c4a158` | Files that HR gives |
| `e4c7a1f9b630` | Removes roleplay and external rounds |
| `f1a6d3b8c247` | Group discussion rounds |

Whoever deploys it: `pip install -r requirements.txt`, `alembic upgrade head`, set `E2B_API_KEY` and `E2B_KITS_READY=true` for the API and the worker (`E2B_MAX_PREVIEWS` is optional), then restart both.

## 11. Not possible yet

- Candidates cannot take a group discussion. Groups, times and the discussion itself are a separate part.
- AI does not put a group discussion in its own plan. HR can add one or ask for it.
- AI cannot open links or read scanned PDFs. A person marks what needs them.
- A project has no internet, and nothing else can be installed.
- At most 3 previews are open at the same time, for everyone together.
- Jobs that had a roleplay or external round lost it. Their shares have to be corrected to 100 and approved again.

## 12. All APIs

179 APIs of the hiring flow: 15 new, 67 changed, 51 not called by the frontend yet.

- **NEW** and **CHANGED** compare with `develop` before this work. CHANGED also covers a small change, such as a new value of `kind`.
- "Not called by the frontend yet" comes from a search in `frontend/src`.
- **Send** and **`data` of the answer** name a type of [section 13](#13-all-types). `Page<T>` is `{items: T[], total, page, page_size}`. `EmptyData` is `{}`.
- Every API can also answer 401.

### Jobs

#### `GET /jobs`

`list_jobs`

Requires `campaigns.read` or `candidates.read`. Every job of the organisation, whether made in a campaign or on its own, newest first. Use it to choose the job when adding people without a campaign.

- **Query:** `search?: string | null`, `status?: JobStatus | null`, `page?: number`, `page_size?: number`
- **`data` of the answer:** 200: `Page<JobListItem>`
- **Errors:** **403** No permission for this action. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `POST /jobs`

`create_job`

Requires `campaigns.create`. The skills are matched against the resumes of people added to this job without a campaign. A campaign that later uses the job keeps its own skills.

- **Send:** `JobCreate`
- **`data` of the answer:** 201: `JobRead`
- **Errors:** **403** No permission for this action. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `GET /jobs/{job_id}`

`get_job`

Requires `campaigns.read` or `candidates.read`.

- **`data` of the answer:** 200: `JobRead`
- **Errors:** **403** No permission for this action. **404** The job does not exist in your organisation. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `PATCH /jobs/{job_id}`

`update_job`

Requires `campaigns.update`. Send only what changed; `skills`, when sent, replaces the list. `closed`: nobody new can be added to the job.

- **Send:** `JobUpdate`
- **`data` of the answer:** 200: `JobRead`
- **Errors:** **403** No permission for this action. **404** The job does not exist in your organisation. **409** The details cannot change: a campaign uses the job (change them there), or someone has applied. Status, openings and skills can still change. **422** Validation failed. `data.errors` lists each `field` and `error`

### Campaigns

#### `GET /campaigns`

`list_campaigns`

Requires `campaigns.read`. People with only `candidates.review` get the campaigns they are assigned to.

- **Query:** `search?: string | null`, `status?: CampaignStatus | null`, `sort?: CampaignSort`, `page?: number`, `page_size?: number`
- **`data` of the answer:** 200: `Page<CampaignListItem>`
- **Errors:** **403** No permission for this action. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `POST /campaigns`

`create_campaign` · **CHANGED**

Requires `campaigns.create`. The draft opens today and closes in 30 days, in the organisation's timezone.

- **Send:** `CampaignCreate`
- **`data` of the answer:** 201: `CampaignRead`
- **Errors:** **403** No permission for this action. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `GET /campaigns/templates`

`list_campaign_templates` · **CHANGED**

Requires `campaigns.create`. The choices for a new campaign. `steps` is only an example of its rounds: a new job starts without rounds, and AI suggests them.

- **`data` of the answer:** 200: `TemplateList`
- **Errors:** **403** No permission for this action

#### `GET /campaigns/{campaign_id}`

`get_campaign` · **CHANGED**

Requires `campaigns.read`, or `candidates.review` for an assigned campaign. `setup` holds everything for the setup and settings screens. It is null for people without `campaigns.update`.

- **`data` of the answer:** 200: `CampaignRead`
- **Errors:** **403** No permission for this action. **404** Not found in your organisation, or not assigned to you. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `PATCH /campaigns/{campaign_id}`

`update_campaign` · **CHANGED**

Requires `campaigns.update`. Made for saving while typing: a draft accepts incomplete values, and publishing checks them. `jobs` holds one or more jobs: send `job_id` for a job that exists, or leave it out to create one. After publishing, the values must be complete, and dates, openings and jobs can change until the campaign closes. The name can change until the first application, and the details of a job while nobody applied for it and no other campaign uses it. `setup_step` can always be saved.

- **Send:** `CampaignUpdate`
- **`data` of the answer:** 200: `CampaignRead`
- **Errors:** **403** No permission for this action. **404** Not found in your organisation, or not assigned to you. **409** Someone else saved first, the campaign is closed, someone has already applied, or another campaign uses the job. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `POST /campaigns/{campaign_id}/suggestions`

`suggest_campaign_setup`

Requires `campaigns.update`. Prepares one job, which needs a description of 40 characters or more. Only in a draft, or for an inactive job that nobody applied for. Starts a background job that replaces the skills of that job. A skill that is suggested again keeps its rounds; rounds of the others need approval again. When a person has changed the skills, the answer is 409 with `data.needs_confirmation`: ask, then send `replace_edits=true`. In a draft it also suggests who can apply, when that is still empty or this is the only job. Rounds come next, with `POST /campaigns/{campaign_id}/rounds/suggestions`. Follow the job with `GET /background-jobs/{job_id}`, then load the campaign again. A second request while the job is unfinished returns the same job.

- **Query:** `job_id?: string | null`, `replace_edits?: boolean`
- **`data` of the answer:** 202: `JobQueued`
- **Errors:** **403** No permission for this action. **404** Not found in your organisation, or not assigned to you. **409** People can already apply for this job, someone has started, it is finalised, or a person's changes would be lost. **422** No job was chosen, or its description is too short

#### `PUT /campaigns/{campaign_id}/skills`

`save_campaign_skills` · **CHANGED**

Requires `campaigns.update`. Send the full list of one job. Skills keep their IDs. A removed skill also removes its questions. The shares may differ from 100 while a draft. A change removes the approval of `skills`, and of the rounds that use a changed skill. Other rounds stay approved.

- **Query:** `job_id?: string | null`
- **Send:** `SkillsUpdate`
- **`data` of the answer:** 200: `CampaignRead`
- **Errors:** **403** No permission for this action. **404** Not found in your organisation, or not assigned to you. **409** Someone else saved first, the campaign is closed, or it is locked because someone has started. After publishing also when the setup would become incomplete: `data.missing` then lists `{step, job_id, text}`. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `PUT /campaigns/{campaign_id}/rules`

`save_campaign_rules` · **CHANGED**

Requires `campaigns.update`. Still possible after someone has started. A change removes the approval of `rules`, and after publishing checks all applications again. Rules only flag people. They never remove anyone.

- **Send:** `RulesUpdate`
- **`data` of the answer:** 200: `CampaignRead`
- **Errors:** **403** No permission for this action. **404** Not found in your organisation, or not assigned to you. **409** Someone else saved first, or the campaign is closed. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `PUT /campaigns/{campaign_id}/steps`

`save_campaign_steps` · **CHANGED**

Requires `campaigns.update`. Send the full list of 1 to 10 rounds of one job, in order: this adds, changes, reorders and removes rounds. Send the `id` of a saved round to keep its content. A change removes the approval of `steps`; a new name, skill or topic also removes the approval of that round. A removed round loses its content.

- **Query:** `job_id?: string | null`
- **Send:** `StepsUpdate`
- **`data` of the answer:** 200: `CampaignRead`
- **Errors:** **403** No permission for this action. **404** Not found in your organisation, or not assigned to you. **409** Someone else saved first, the campaign is closed, or it is locked because someone has started. After publishing also when the setup would become incomplete: `data.missing` then lists `{step, job_id, text}`. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `POST /campaigns/{campaign_id}/approvals/{part}`

`approve_campaign_part` · **CHANGED**

Requires `campaigns.update`. `skills` and `steps` (the rounds, without their content) are approved for each job and need shares that total 100. Every must-have skill must be in a round. `rules` belong to all jobs, so `job_id` is ignored. The body is optional. Approving twice keeps the first approval.

- **Query:** `job_id?: string | null`
- **Send:** `ApprovalCreate | null`
- **`data` of the answer:** 200: `CampaignRead`
- **Errors:** **403** No permission for this action. **404** Not found in your organisation, or not assigned to you. **409** Someone else saved first, the campaign is closed, or it is locked because someone has started. After publishing also when the setup would become incomplete: `data.missing` then lists `{step, job_id, text}`. **422** Nothing to approve, the shares do not total 100, or the rounds miss a must-have skill

#### `DELETE /campaigns/{campaign_id}/approvals/{part}`

`reopen_campaign_part` · **CHANGED**

Requires `campaigns.update`. Removes the approval, so that the part can be changed and approved again.

- **Query:** `job_id?: string | null`
- **`data` of the answer:** 200: `CampaignRead`
- **Errors:** **403** No permission for this action. **404** Not found in your organisation, or not assigned to you. **409** Someone else saved first, the campaign is closed, or it is locked because someone has started. After publishing also when the setup would become incomplete: `data.missing` then lists `{step, job_id, text}`. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `PUT /campaigns/{campaign_id}/monitoring`

`set_campaign_monitoring` · **CHANGED**

Requires `campaigns.update`. Sets the choice for every step of every job, until the campaign closes. A change raises `notice_version`, so people who have not started must accept the new notice.

- **Send:** `MonitoringUpdate`
- **`data` of the answer:** 200: `CampaignRead`
- **Errors:** **403** No permission for this action. **404** Not found in your organisation, or not assigned to you. **409** The campaign is closed, or it has no step. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `GET /campaigns/{campaign_id}/notice`

`get_campaign_notice` · **CHANGED**

Requires `campaigns.update`. The exact data notice, and the monitoring notice of each step, for one job.

- **Query:** `job_id?: string | null`
- **`data` of the answer:** 200: `CampaignNotice`
- **Errors:** **403** No permission for this action. **404** Not found in your organisation, or not assigned to you. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `GET /campaigns/{campaign_id}/reviewer-options`

`list_campaign_reviewer_options`

Requires `campaigns.update`. Active teammates whose role lets them read or review candidates. Viewers are not listed.

- **`data` of the answer:** 200: `ReviewerOptions`
- **Errors:** **403** No permission for this action. **404** Not found in your organisation, or not assigned to you. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `PUT /campaigns/{campaign_id}/reviewers`

`set_campaign_reviewers` · **CHANGED**

Requires `campaigns.update`. Replaces the full list, in every status. Ratings that were already given are kept.

- **Send:** `ReviewersUpdate`
- **`data` of the answer:** 200: `CampaignRead`
- **Errors:** **403** No permission for this action. **404** Not found in your organisation, or not assigned to you. **422** Someone in the list cannot rate candidates

#### `GET /campaigns/{campaign_id}/missing`

`get_campaign_missing`

Requires `campaigns.update`. Each item names the setup screen that fixes it, and the job when it is about one. Inactive jobs are not checked.

- **`data` of the answer:** 200: `MissingItems`
- **Errors:** **403** No permission for this action. **404** Not found in your organisation, or not assigned to you. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `POST /campaigns/{campaign_id}/publish`

`publish_campaign` · **CHANGED**

Requires `campaigns.update`. Creates the public link. Every active job must be finalised, and candidates must be able to take each of its rounds on Verviq. When something is missing, the answer is 409 and `data.missing` lists `{step, job_id, text}`.

- **`data` of the answer:** 200: `CampaignRead`
- **Errors:** **403** No permission for this action. **404** Not found in your organisation, or not assigned to you. **409** Something is missing, or the campaign is not a draft. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `POST /campaigns/{campaign_id}/status`

`change_campaign_status` · **CHANGED**

Requires `campaigns.update`. Resuming sends a message to people with an open step. A closed campaign cannot open again: copy it.

- **Send:** `StatusUpdate`
- **`data` of the answer:** 200: `CampaignRead`
- **Errors:** **403** No permission for this action. **404** Not found in your organisation, or not assigned to you. **409** Not possible in the current status. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `POST /campaigns/{campaign_id}/copy`

`copy_campaign` · **CHANGED**

Requires `campaigns.create`. Makes a draft with the same job, skills, rules, steps, questions and reviewers, and new dates. Candidates and approvals of the setup are not copied. Approved test questions stay approved.

- **`data` of the answer:** 201: `CampaignRead`
- **Errors:** **403** No permission for this action. **404** Not found in your organisation, or not assigned to you. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `GET /campaigns/{campaign_id}/qr`

`get_campaign_qr`

Requires `campaigns.update`. The QR code of the public link, as SVG text.

- **`data` of the answer:** 200: `QrCode`
- **Errors:** **403** No permission for this action. **404** Not found in your organisation, or not assigned to you. **409** The campaign was never published. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `GET /campaigns/{campaign_id}/progress`

`get_campaign_progress` · **CHANGED**

Requires `campaigns.read`, or `candidates.review` for an assigned campaign. Only counts, never names.

- **`data` of the answer:** 200: `CampaignProgress`
- **Errors:** **403** No permission for this action. **404** Not found in your organisation, or not assigned to you. **422** Validation failed. `data.errors` lists each `field` and `error`

### Rounds

#### `GET /discussion-topics`

`list_topics_for_round` · **NEW**

Requires `campaigns.update`. Newest first. Copy `title` and `description` into `topic` and `background` of the round, and save it with `PUT /rounds/{step_id}/content`. A later change of the topic does not change the round.

- **Query:** `field?: WorkField | null`, `level?: Level | null`, `search?: string | null`, `page?: number`, `page_size?: number`
- **`data` of the answer:** 200: `Page<TopicRead>`
- **Errors:** **403** No permission for this action

#### `GET /campaigns/{campaign_id}/rounds`

`list_job_rounds` · **CHANGED** · **not called by the frontend yet**

Requires `campaigns.update`. Everything for the screens of one job: its rounds with their content, what each one still needs, what blocks finalising and publishing, and the AI requests that are running. Includes correct options and characters, so never show it to a candidate.

- **Query:** `job_id?: string | null`
- **`data` of the answer:** 200: `JobRounds`
- **Errors:** **403** No permission for this action. **404** Not found in your organisation. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `POST /campaigns/{campaign_id}/rounds/suggestions`

`suggest_job_rounds` · **not called by the frontend yet**

Requires `campaigns.update`. Approve the skills first. AI chooses 2 to 4 rounds from the fixed kinds, with a name, reason, skills, topics, minutes and share for each. It replaces the rounds of the job and their content. When a person changed them, the answer is 409 with `data.needs_confirmation`: ask, then send `replace_edits=true`. Nothing is approved by it. Follow each job with `GET /background-jobs/{job_id}`, then load the rounds again.

- **Query:** `job_id?: string | null`, `replace_edits?: boolean`
- **`data` of the answer:** 202: `JobQueued`
- **Errors:** **403** No permission for this action. **404** Not found in your organisation. **409** The part before it is not approved yet, a person's changes would be lost (`data.needs_confirmation`), the job is finalised, or people can already apply. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `POST /campaigns/{campaign_id}/rounds/content/suggestions`

`suggest_all_round_content` · **not called by the frontend yet**

Requires `campaigns.update`. Approve the rounds first (`POST /campaigns/{campaign_id}/approvals/steps`). Starts one background job for each round without content. Rounds that have content are not changed. Follow each job with `GET /background-jobs/{job_id}`, then load the rounds again.

- **Query:** `job_id?: string | null`
- **`data` of the answer:** 202: `JobsQueued`
- **Errors:** **403** No permission for this action. **404** Not found in your organisation. **409** The part before it is not approved yet, a person's changes would be lost (`data.needs_confirmation`), the job is finalised, or people can already apply. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `POST /campaigns/{campaign_id}/round-requests`

`request_round` · **not called by the frontend yet**

Requires `campaigns.update`. For a round that is not in the menu, such as a Figma test. AI finds the closest kind of round. Changes nothing: read the option with `GET /round-requests/{job_id}`, and add it with `PUT /campaigns/{campaign_id}/steps`. A second request while the first is unfinished returns the first.

- **Query:** `job_id?: string | null`
- **Send:** `RoundRequestCreate`
- **`data` of the answer:** 202: `JobQueued`
- **Errors:** **403** No permission for this action. **404** Not found in your organisation. **409** The part before it is not approved yet, a person's changes would be lost (`data.needs_confirmation`), the job is finalised, or people can already apply. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `GET /round-requests/{job_id}`

`get_round_request` · **CHANGED** · **not called by the frontend yet**

Requires `campaigns.update`. Ask again every few seconds until `status` is `done` or `failed`.

- **`data` of the answer:** 200: `RoundRequestRead`
- **Errors:** **403** No permission for this action. **404** Not found in your organisation. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `POST /rounds/{step_id}/suggestions`

`suggest_round_content` · **not called by the frontend yet**

Requires `campaigns.update`. Replaces the content of this round only, and removes its approval. When a person changed the content, the answer is 409 with `data.needs_confirmation`: ask, then send `replace_edits=true`. Follow the job with `GET /background-jobs/{job_id}`, then load the rounds again.

- **Query:** `replace_edits?: boolean`
- **`data` of the answer:** 202: `JobQueued`
- **Errors:** **403** No permission for this action. **404** Not found in your organisation. **409** The part before it is not approved yet, a person's changes would be lost (`data.needs_confirmation`), the job is finalised, or people can already apply. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `POST /rounds/{step_id}/project/check`

`check_round_project` · **NEW** · **not called by the frontend yet**

Requires `campaigns.update`. Save the content first. Runs the saved hidden tests with the saved solution: all must pass, and not all may pass with the starter files. Follow each job with `GET /background-jobs/{job_id}`, then load the rounds again. Then `content.project.test_count` has a number when it is fine, and `check_problems` says what is wrong when it is not. It never changes the files or the approval.

- **`data` of the answer:** 202: `JobQueued`
- **Errors:** **403** No permission for this action. **404** Not found in your organisation. **409** Not a project, no hidden tests or solution are saved, the job is finalised, or people can already apply. **422** Validation failed. `data.errors` lists each `field` and `error`. **503** Projects cannot run right now

#### `POST /rounds/{step_id}/questions/{question_id}/suggestions`

`suggest_round_question` · **not called by the frontend yet**

Requires `campaigns.update`. Replaces one question of a test or interview with a new one about the same skill. It keeps its ID, place and type, and the round must be approved again.

- **`data` of the answer:** 202: `JobQueued`
- **Errors:** **403** No permission for this action. **404** Not found in your organisation. **409** The part before it is not approved yet, a person's changes would be lost (`data.needs_confirmation`), the job is finalised, or people can already apply. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `PUT /rounds/{step_id}/content`

`save_round_content` · **CHANGED** · **not called by the frontend yet**

Requires `campaigns.update`. Only for `work_task` and `group_discussion`; a test and an interview have questions, with their own APIs. `content.kind` must be the kind of the round. The marks may differ from 100 until the round is approved. A change removes the approval of this round.

- **Send:** `RoundContentUpdate`
- **`data` of the answer:** 200: `JobRounds`
- **Errors:** **403** No permission for this action. **404** Not found in your organisation. **409** Someone else saved first, the job is finalised, the campaign is closed, or someone applied or was invited. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `PUT /rounds/{step_id}/interview-setup`

`save_interview_setup` · **CHANGED** · **not called by the frontend yet**

Requires `campaigns.update`. Choose 1 to 5 interviewers, the part each one leads, and the share of questions about the resume. Do it before AI writes the questions: it writes them for these interviewers. A change removes the approval of this round. When a question belongs to an interviewer who was removed, `problems` says so.

- **Send:** `InterviewSetupUpdate`
- **`data` of the answer:** 200: `JobRounds`
- **Errors:** **403** No permission for this action. **404** Not found in your organisation. **409** Someone else saved first, the job is finalised, the campaign is closed, or someone applied or was invited. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `POST /rounds/{step_id}/approval`

`approve_round` · **CHANGED** · **not called by the frontend yet**

Requires `campaigns.update`. Approve the rounds of the job first. Also approves every draft question of the round. 409 with `data.problems` when something is missing. Approving twice keeps the first approval.

- **Send:** `VersionRequest`
- **`data` of the answer:** 200: `JobRounds`
- **Errors:** **403** No permission for this action. **404** Not found in your organisation. **409** Someone else saved first, the job is finalised, the campaign is closed, or someone applied or was invited. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `DELETE /rounds/{step_id}/approval`

`reopen_round` · **CHANGED** · **not called by the frontend yet**

Requires `campaigns.update`. Not possible once people can apply for the job.

- **`data` of the answer:** 200: `JobRounds`
- **Errors:** **403** No permission for this action. **404** Not found in your organisation. **409** Someone else saved first, the job is finalised, the campaign is closed, or someone applied or was invited. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `POST /campaigns/{campaign_id}/finalisation`

`finalise_job` · **CHANGED** · **not called by the frontend yet**

Requires `campaigns.update`. The last step before publishing. Skills, rounds and the content of every round must be approved; if not, the answer is 409 and `data.missing` lists `{step, job_id, text}`. A finalised job is read only until it is reopened. A job with a round that cannot run on Verviq yet can be finalised, but not published.

- **Query:** `job_id?: string | null`
- **Send:** `VersionRequest`
- **`data` of the answer:** 200: `JobRounds`
- **Errors:** **403** No permission for this action. **404** Not found in your organisation. **409** Someone else saved first, the job is finalised, the campaign is closed, or someone applied or was invited. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `DELETE /campaigns/{campaign_id}/finalisation`

`reopen_job` · **CHANGED** · **not called by the frontend yet**

Requires `campaigns.update`. The approvals stay until something changes. Not possible once people can apply for the job.

- **Query:** `job_id?: string | null`
- **`data` of the answer:** 200: `JobRounds`
- **Errors:** **403** No permission for this action. **404** Not found in your organisation. **409** Someone else saved first, the job is finalised, the campaign is closed, or someone applied or was invited. **422** Validation failed. `data.errors` lists each `field` and `error`

### Projects

#### `GET /project-kits`

`list_project_kits` · **NEW** · **not called by the frontend yet**

Requires `campaigns.update`. The choices for `content.project.kit` of a work task. A kit has everything installed, because a project has no internet.

- **`data` of the answer:** 200: `KitList`
- **Errors:** **403** No permission for this action

#### `POST /candidate/attempts/{attempt_id}/project/tests`

`test_project` · **NEW** · **not called by the frontend yet**

Requires the candidate session. Save the files first with `PUT /candidate/attempts/{attempt_id}/work-task`: it tests what is saved. Then load `GET /candidate/attempts/{attempt_id}/project/runs/{run_id}` every second. The hidden tests run after submitting.

- **`data` of the answer:** 202: `ProjectRunRead`
- **Errors:** **403** Wrong origin. **404** Not found for this candidate. **409** Not a project, already submitted, the time is over, nothing is saved, the last run is not finished, or all runs are used. **503** Projects cannot run right now, or too many are open. Show the message

#### `POST /candidate/attempts/{attempt_id}/project/preview`

`open_project_preview` · **NEW** · **not called by the frontend yet**

Requires the candidate session. Opens what is saved, and `url` can be shown in a frame beside the code. Call it again after a save: the open preview is updated and usually keeps its `url`. It closes 10 minutes after the last call. Follow it with `GET /candidate/attempts/{attempt_id}/project/runs/{run_id}`.

- **`data` of the answer:** 202: `ProjectRunRead`
- **Errors:** **403** Wrong origin. **404** Not found for this candidate. **409** Not a project, already submitted, the time is over, nothing is saved, the last run is not finished, or all runs are used. **503** Projects cannot run right now, or too many are open. Show the message

#### `GET /candidate/attempts/{attempt_id}/project/runs/{run_id}`

`get_project_run` · **NEW** · **not called by the frontend yet**

Requires the candidate session. Load it until `status` is not `running`.

- **`data` of the answer:** 200: `ProjectRunRead`
- **Errors:** **404** Not found for this candidate

#### `POST /applications/{application_id}/attempts/{attempt_id}/project/preview`

`open_submitted_project` · **NEW** · **not called by the frontend yet**

Requires `candidates.read`, or `candidates.review` for an assigned candidate. Only after submitting. The preview closes after 10 minutes. Follow it with `GET /applications/{application_id}/attempts/{attempt_id}/project/runs/{run_id}`.

- **`data` of the answer:** 202: `ProjectRunRead`
- **Errors:** **403** No permission for this action. **404** Not found in your organisation. **409** Not submitted, no project was handed in, the last preview is still starting, or all runs are used. **503** Projects cannot run right now, or too many are open. Show the message

#### `GET /applications/{application_id}/attempts/{attempt_id}/project/runs/{run_id}`

`get_submitted_project_run` · **NEW** · **not called by the frontend yet**

Requires `candidates.read`, or `candidates.review` for an assigned candidate. Load it until `status` is not `running`.

- **`data` of the answer:** 200: `ProjectRunRead`
- **Errors:** **403** No permission for this action. **404** Not found in your organisation

### Files

#### `POST /files`

`upload_file` · **CHANGED** · **not called by the frontend yet**

Send `multipart/form-data`. Requires `campaigns.create` or `campaigns.update` for a `job_description` or a `task_file`, and `candidates.create` or `candidates.update` for a `resume`. A `submission` is refused here: candidates hand it in themselves. Only PDF and DOCX, up to 10 MB. A `task_file` can also be XLSX, CSV, PNG, JPG or WEBP. Put its `id` in `content.attachments` of a work task. The file is stored privately. Use the returned `id` in other APIs.

- **Send:** `multipart/form-data` with `kind`, `file`
- **`data` of the answer:** 201: `FileRead`
- **Errors:** **403** No permission for this kind of file, or wrong origin. **413** The file is larger than 10 MB. **415** Not a type that this kind accepts, or the content does not fit the name. **503** File storage is not set up or not available

#### `GET /files/{file_id}/link`

`get_file_link` · **not called by the frontend yet**

Requires `campaigns.read` for a `job_description` or a `task_file`, and `candidates.read` for a `resume` or a `submission`. The link works for 5 minutes, for anyone who has it. Ask for a new one each time.

- **`data` of the answer:** 200: `FileLink`
- **Errors:** **403** No permission for this kind of file. **404** Not found in your organisation. **503** File storage is not set up or not available

### Questions

#### `GET /campaigns/{campaign_id}/questions`

`list_campaign_questions` · **CHANGED**

Requires `campaigns.update`. Includes drafts, correct options and expected answers, so never show it to a candidate.

- **Query:** `job_id?: string | null`
- **`data` of the answer:** 200: `QuestionsRead`
- **Errors:** **403** No permission. **404** Not found in your organisation

#### `POST /campaigns/{campaign_id}/test-questions`

`add_test_question` · **CHANGED**

Requires `campaigns.update`. It is added at the end of the test of the job that `skill_id` belongs to, and approved at once. `choice` needs 2 to 6 different options and one correct option; `code` needs starter code, sample tests and hidden tests.

- **Send:** `TestQuestionCreate`
- **`data` of the answer:** 201: `TestQuestionChanged`
- **Errors:** **403** No permission, or the request did not come from the frontend. **404** Not found in your organisation. **409** Someone has started, or the campaign is closed, or it has too many questions

#### `POST /campaigns/{campaign_id}/test-questions/approve-all`

`approve_test_questions`

Requires `campaigns.update`. Send the IDs that were on screen. Only those that are still drafts are approved; the rest are ignored.

- **Query:** `job_id?: string | null`
- **Send:** `ApproveAllRequest`
- **`data` of the answer:** 200: `ApprovedQuestions`
- **Errors:** **403** No permission, or the request did not come from the frontend. **404** Not found in your organisation. **409** Someone has started, or the campaign is closed

#### `PUT /campaigns/{campaign_id}/test-questions/order`

`order_test_questions` · **CHANGED**

Requires `campaigns.update`. Send every question ID of one test once, drafts too. If the list no longer matches, nothing changes: load the questions again.

- **Query:** `job_id?: string | null`
- **Send:** `OrderRequest`
- **`data` of the answer:** 200: `TestQuestionsChanged`
- **Errors:** **403** No permission, or the request did not come from the frontend. **404** Not found in your organisation. **409** Someone has started, or the campaign is closed, or the list of questions has changed

#### `POST /campaigns/{campaign_id}/test-questions/from-saved`

`add_saved_questions_to_campaign` · **CHANGED**

Requires `campaigns.update`. Copies are added at the end and approved at once. Each gets the skill of the job with the same name, or `skill_id` when there is none. Without either, nothing is added and the answer is 422.

- **Query:** `job_id?: string | null`
- **Send:** `FromSavedRequest`
- **`data` of the answer:** 201: `TestQuestionsChanged`
- **Errors:** **403** No permission, or the request did not come from the frontend. **404** Not found in your organisation. **409** Someone has started, or the campaign is closed, or it has too many questions

#### `PATCH /test-questions/{question_id}`

`update_test_question` · **CHANGED**

Requires `campaigns.update`. Send only what changed. Saving also approves the question.

- **Send:** `TestQuestionUpdate`
- **`data` of the answer:** 200: `TestQuestionChanged`
- **Errors:** **403** No permission, or the request did not come from the frontend. **404** Not found in your organisation. **409** Someone has started, or the campaign is closed

#### `DELETE /test-questions/{question_id}`

`remove_test_question`

Requires `campaigns.update`. The last approved question of a published test cannot be removed.

- **`data` of the answer:** 200: `CampaignVersion`
- **Errors:** **403** No permission, or the request did not come from the frontend. **404** Not found in your organisation. **409** Someone has started, or the campaign is closed, or it is the last question of a published step

#### `POST /test-questions/{question_id}/approve`

`approve_test_question` · **CHANGED**

Requires `campaigns.update`. Approving an approved question changes nothing.

- **`data` of the answer:** 200: `TestQuestionChanged`
- **Errors:** **403** No permission, or the request did not come from the frontend. **404** Not found in your organisation. **409** Someone has started, or the campaign is closed

#### `POST /campaigns/{campaign_id}/interview-questions`

`add_interview_question`

Requires `campaigns.update`. It is added to the job that `skill_id` belongs to. Interview questions have no approval of their own: approving the round approves them.

- **Send:** `InterviewQuestionCreate`
- **`data` of the answer:** 201: `InterviewQuestionChanged`
- **Errors:** **403** No permission, or the request did not come from the frontend. **404** Not found in your organisation. **409** Someone has started, or the campaign is closed, or it has too many questions

#### `PATCH /interview-questions/{question_id}`

`update_interview_question`

Requires `campaigns.update`. Send only what changed.

- **Send:** `InterviewQuestionUpdate`
- **`data` of the answer:** 200: `InterviewQuestionChanged`
- **Errors:** **403** No permission, or the request did not come from the frontend. **404** Not found in your organisation. **409** Someone has started, or the campaign is closed

#### `DELETE /interview-questions/{question_id}`

`remove_interview_question`

Requires `campaigns.update`. The last question of a published interview cannot be removed.

- **`data` of the answer:** 200: `CampaignVersion`
- **Errors:** **403** No permission, or the request did not come from the frontend. **404** Not found in your organisation. **409** Someone has started, or the campaign is closed, or it is the last question of a published step

#### `GET /saved-questions`

`list_saved_questions` · **CHANGED**

Requires `campaigns.update`. Newest first.

- **Query:** `search?: string | null`, `type?: QuestionType | null`, `page?: number`, `page_size?: number`
- **`data` of the answer:** 200: `Page<SavedQuestionRead>`
- **Errors:** **403** No permission

#### `POST /saved-questions`

`save_question` · **CHANGED**

Requires `campaigns.update`. Keeps a copy that later campaigns can add. Works for a locked campaign too. Saving the same question again updates the copy.

- **Send:** `SaveQuestionRequest`
- **`data` of the answer:** 201: `SavedQuestionRead`
- **Errors:** **403** No permission, or the request did not come from the frontend. **404** Not found in your organisation

#### `DELETE /saved-questions/{saved_question_id}`

`remove_saved_question`

Requires `campaigns.update`. Campaigns that already use it keep their copy.

- **`data` of the answer:** 200: `EmptyData`
- **Errors:** **403** No permission, or the request did not come from the frontend. **404** Not found in your organisation

### Templates

#### `GET /templates`

`list_job_templates` · **CHANGED**

Requires `templates.read`. `ready_made` holds the ones by Verviq, and `items` the saved ones of the organisation, newest first. `search` looks only at the saved ones.

- **Query:** `search?: string | null`, `page?: number`, `page_size?: number`
- **`data` of the answer:** 200: `TemplateLibrary`
- **Errors:** **403** No permission for this action. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `POST /templates`

`create_job_template` · **CHANGED**

Requires `templates.create`. Keeps a copy of the whole setup of a job, without its candidates, openings, dates and rules. Later changes of the job do not change the template.

- **Send:** `TemplateCreate`
- **`data` of the answer:** 201: `TemplateRead`
- **Errors:** **403** No permission for this action. **422** Validation failed. `data.errors` lists each `field` and `error`. **404** It does not exist in your organisation. **409** A part of the job is not approved yet. `data.missing` lists them

#### `GET /templates/{template_id}`

`get_job_template` · **CHANGED** · **not called by the frontend yet**

Requires `templates.read`. The whole setup, to look at it before it is used.

- **`data` of the answer:** 200: `TemplateRead`
- **Errors:** **403** No permission for this action. **422** Validation failed. `data.errors` lists each `field` and `error`. **404** It does not exist in your organisation. **409** The saved template can no longer be used

#### `PATCH /templates/{template_id}`

`update_job_template` · **CHANGED** · **not called by the frontend yet**

Requires `templates.update`. To change what is in it, make a job from it, edit the job and save that one as a new template.

- **Send:** `TemplateUpdate`
- **`data` of the answer:** 200: `TemplateRead`
- **Errors:** **403** No permission for this action. **422** Validation failed. `data.errors` lists each `field` and `error`. **404** It does not exist in your organisation. **409** The saved template can no longer be used

#### `DELETE /templates/{template_id}`

`delete_job_template` · **not called by the frontend yet**

Requires `templates.delete`. Jobs that were made from it do not change.

- **`data` of the answer:** 200: `EmptyData`
- **Errors:** **403** No permission for this action. **422** Validation failed. `data.errors` lists each `field` and `error`. **404** It does not exist in your organisation

#### `POST /campaigns/{campaign_id}/jobs/from-template`

`add_job_from_template` · **CHANGED** · **not called by the frontend yet**

Requires `campaigns.update`. The new job has its own copy of the details, skills, rounds, interviewers and questions. Nothing in it is approved yet, and it has no candidates. It is `active` in a draft campaign and `inactive` in a published one, until it is finalised and made active.

- **Send:** `JobFromTemplate`
- **`data` of the answer:** 201: `JobAdded`
- **Errors:** **403** No permission for this action. **422** Validation failed. `data.errors` lists each `field` and `error`. **404** It does not exist in your organisation. **409** Someone else saved the campaign first, it is closed, it already has 20 jobs, or the template can no longer be used

#### `POST /campaigns/{campaign_id}/jobs/{job_id}/duplicate`

`duplicate_campaign_job` · **CHANGED** · **not called by the frontend yet**

Requires `campaigns.update`. Use it to change a job that is locked because someone applied. The title starts with `Copy of`. The new job has its own copy of the details, skills, rounds, interviewers and questions. Nothing in it is approved yet, and it has no candidates. It is `active` in a draft campaign and `inactive` in a published one, until it is finalised and made active.

- **Send:** `JobDuplicate`
- **`data` of the answer:** 201: `JobAdded`
- **Errors:** **403** No permission for this action. **422** Validation failed. `data.errors` lists each `field` and `error`. **404** It does not exist in your organisation. **409** Someone else saved the campaign first, it is closed, it already has 20 jobs, or the template can no longer be used

### Background jobs

#### `GET /background-jobs/{job_id}`

`get_background_job`

For any active member of the organisation that started it. Shows only the progress; read the result from the module's own API. Ask again every few seconds until the status is `done` or `failed`.

- **`data` of the answer:** 200: `BackgroundJobJobRead`
- **Errors:** **403** The account or organisation is not active, or a platform admin asked. **404** Not found in your organisation

### Public

#### `GET /public/campaigns/{slug}`

`get_public_campaign` · **CHANGED**

Public. `state` decides what to show: the form only when `open`, otherwise a message. `details` is null unless `open`.

- **`data` of the answer:** 200: `PublicCampaign`
- **Errors:** **404** Unknown address, a draft, or the organisation is not active

#### `POST /public/campaigns/{slug}/applications`

`apply_to_campaign`

Public. Send `multipart/form-data`. A new person gets 201 with `status: created` and the candidate cookie: open the candidate's page. An email that already applied in this campaign, or that has another application in progress with this organisation, gets 200 with `status: check_email` and no cookie: show `Check your email`. The answer is the same in both cases, so nobody learns where an email applied. Someone who does not meet a rule can still apply. Send the fields of `details.fields`; others are ignored. A person applies for one job in a campaign. A refused resume (413, 415) saves nothing.

- **Send:** `multipart/form-data` with `name`, `email`, `phone`, `accept_notice?`, `degree?`, `graduation_year?`, `marks_percent?`, `experience_years?`, `location?`, `job_id?`, `resume?`
- **`data` of the answer:** 201: `ApplyResult`, 200: `ApplyResult`
- **Errors:** **403** The request did not come from the frontend. **404** Unknown address, a draft, or the organisation is not active. **409** Not open. `data.state` is `not_open`, `paused` or `closed`. **413** The resume is larger than 5 MB. **415** The resume is not a real PDF or DOCX file. **422** Validation failed. `data.errors` names each field. **429** Too many requests from this network in the last hour

#### `POST /public/links`

`request_personal_link`

Public. Always gives the same answer, whether or not the email applied, so nobody can find out who did. At most one email is sent each minute for each job the person applied for.

- **Send:** `LinkRequest`
- **`data` of the answer:** 200: `EmptyData`
- **Errors:** **403** The request did not come from the frontend. **429** Too many requests from this network in the last hour

### Candidate

#### `POST /candidate/session`

`open_candidate_session`

Public: the token is the only credential. Read it from the part of the address after `#`, so it stays out of server logs. Sets the candidate cookie for 7 days. The link can be used again until it expires.

- **Send:** `SessionRequest`
- **`data` of the answer:** 200: `EmptyData`
- **Errors:** **403** The request did not come from the frontend. **429** Too many requests from this network in the last hour

#### `POST /candidate/logout`

`close_candidate_session`

Public. Removes the candidate cookie. Always succeeds.

- **`data` of the answer:** 200: `EmptyData`
- **Errors:** **403** The request did not come from the frontend

#### `GET /candidate/me`

`get_candidate_page` · **CHANGED**

Requires the candidate cookie. Holds one next step, chosen by the server. Never holds a score, a reason, or that the application is on hold.

- **`data` of the answer:** 200: `CandidatePage`

#### `POST /candidate/data-notice`

`accept_data_notice`

Requires the candidate cookie. Needed for people the company added. Accepting again changes nothing.

- **`data` of the answer:** 200: `EmptyData`
- **Errors:** **403** The request did not come from the frontend

#### `POST /candidate/help-requests`

`create_help_request`

Requires the candidate cookie. Private: never scored and never sent to AI. The answer comes by email.

- **Send:** `HelpRequestCreate`
- **`data` of the answer:** 201: `OwnHelpRequest`
- **Errors:** **403** The request did not come from the frontend. **409** 5 requests already wait for an answer

#### `POST /candidate/interview-window/request`

`request_interview_time`

Requires the candidate cookie. Also after the time has passed. Asking again replaces the earlier text.

- **Send:** `NewTimeRequest`
- **`data` of the answer:** 200: `EmptyData`
- **Errors:** **403** The request did not come from the frontend. **409** Not in the interview step, no time was set, or it was already started

#### `POST /candidate/deletion-request`

`request_deletion`

Requires the candidate cookie. The company's owner completes it. Asking again changes nothing.

- **`data` of the answer:** 200: `DeletionRequested`
- **Errors:** **403** The request did not come from the frontend

### Candidate steps

#### `GET /candidate/steps/{step_id}/notice`

`get_step_notice` · **CHANGED**

Requires the candidate session. Show it before every step.

- **`data` of the answer:** 200: `AttemptStepNotice`
- **Errors:** **404** Not found for this candidate

#### `POST /candidate/steps/{step_id}/notice`

`accept_step_notice` · **CHANGED**

Requires the candidate session. Send the `version` that was read. Accepting twice changes nothing.

- **Send:** `NoticeAccept`
- **`data` of the answer:** 200: `AttemptStepNotice`
- **Errors:** **403** Wrong origin. **404** Not found for this candidate. **409** The notice has changed. Load it again

#### `POST /candidate/steps/{step_id}/attempts`

`start_attempt` · **CHANGED**

Requires the candidate session. Returns 201 for a new attempt and 200 for the one that is already running, also after a refresh. If the time of a running test is over, it is submitted and returned with the state `submitted`. Load the content next: `GET /candidate/attempts/{attempt_id}` for a test, and the same with `/interview` or `/work-task` for the other kinds.

- **Send:** `AttemptStart`
- **`data` of the answer:** 201: `AttemptSummary`, 200: `AttemptSummary`
- **Errors:** **403** Wrong origin. **404** Not found for this candidate. **409** Cannot start now. `data.reason` is `campaign_not_active`, `step_not_available`, `data_notice_needed`, `monitoring_notice_needed`, `interview_not_open`, `interview_limit_reached` or `already_finished`

#### `GET /candidate/attempts/{attempt_id}`

`get_attempt` · **CHANGED**

Requires the candidate session. A running test comes with its questions and saved answers, never with keys or hidden tests. If the time is over, the test is submitted first. A finished test has no questions or answers.

- **`data` of the answer:** 200: `AttemptRead`
- **Errors:** **404** Not found for this candidate

#### `PUT /candidate/attempts/{attempt_id}/answers/{question_id}`

`save_answer` · **CHANGED**

Requires the candidate session. Replaces the earlier answer. Send `{"option": 1}` for `choice`, `{"text": "..."}` for `written` and `case`, and `{"language": "python", "code": "..."}` for `code`. Answers are accepted up to 5 seconds after the deadline. Send the saves of one question one after another, because the last one to arrive wins.

- **Send:** `AnswerSave`
- **`data` of the answer:** 200: `AnswerSaved`
- **Errors:** **403** Wrong origin. **404** Not found for this candidate. **409** The time is over, the test is finished, or this is not a test. **422** Validation failed, or the answer does not fit the question

#### `POST /candidate/attempts/{attempt_id}/warnings`

`add_attempt_warnings`

Requires the candidate session. Up to 50 at a time, and 500 are kept for one attempt. Sending the same `client_id` again is safe. A warning never stops the step or changes a mark. Send waiting warnings before submitting.

- **Send:** `WarningsCreate`
- **`data` of the answer:** 200: `WarningsSaved`
- **Errors:** **403** Wrong origin. **404** Not found for this candidate. **409** The step is already finished. **422** Validation failed, or a camera warning while camera checks are off

#### `GET /candidate/attempts/{attempt_id}/warnings`

`list_own_attempt_warnings`

Requires the candidate session. For the explanation screen. The team's review is never included.

- **`data` of the answer:** 200: `OwnWarnings`
- **Errors:** **404** Not found for this candidate

#### `POST /candidate/attempts/{attempt_id}/heartbeat`

`send_attempt_heartbeat`

Requires the candidate session. Send it every 10 seconds in an interview. After 20 seconds without contact the interview is paused. Back within 10 minutes, the lost time is added to `deadline_at`; later, the state is `needs_team`. In a test it only returns the state and the time: that clock never pauses.

- **`data` of the answer:** 200: `ContactRead`
- **Errors:** **403** Wrong origin. **404** Not found for this candidate

#### `PATCH /candidate/attempts/{attempt_id}/mode`

`change_attempt_mode` · **CHANGED**

Requires the candidate session. Switching never affects the score. Voice is refused in a test and for a person with approved text only.

- **Send:** `ModeUpdate`
- **`data` of the answer:** 200: `AttemptSummary`
- **Errors:** **403** Wrong origin. **404** Not found for this candidate. **409** The step is already finished, or voice is not available

#### `POST /candidate/attempts/{attempt_id}/submit`

`submit_attempt`

Requires the candidate session. For every kind, and to end an interview. Submitting again returns the same result. Save the last answer and send waiting warnings first.

- **`data` of the answer:** 200: `SubmitRead`
- **Errors:** **403** Wrong origin. **404** Not found for this candidate. **409** The interview was stopped, and the team decides what happens

#### `POST /candidate/attempts/{attempt_id}/explanations`

`add_warning_explanations`

Requires the candidate session. Optional, after submitting, up to 300 characters for each warning. An explanation cannot be changed. An empty list skips it.

- **Send:** `ExplanationsCreate`
- **`data` of the answer:** 200: `OwnWarnings`
- **Errors:** **403** Wrong origin. **404** The attempt or a warning was not found for this candidate. **409** The step is not finished, a warning is already explained, or explanations are closed

### Work tasks

#### `GET /candidate/attempts/{attempt_id}/work-task`

`get_work_task` · **NEW** · **not called by the frontend yet**

Requires the candidate session. Start it first with `POST /candidate/steps/{step_id}/attempts`. The brief, what can be handed in, and what is saved so far. Submit with `POST /candidate/attempts/{attempt_id}/submit`.

- **`data` of the answer:** 200: `WorkTaskRead`
- **Errors:** **404** Not found for this candidate. **409** Not a work task

#### `PUT /candidate/attempts/{attempt_id}/work-task`

`save_work_task` · **NEW** · **not called by the frontend yet**

Requires the candidate session. Send everything that is written, because it replaces what was saved. Save every few seconds while typing. Files have their own API and are not changed here. The files of a project do belong here. `code` is read, never run.

- **Send:** `WorkSave`
- **`data` of the answer:** 200: `WorkSaved`
- **Errors:** **403** Wrong origin. **404** Not found for this candidate. **409** Not a work task, already submitted, or the time is over. **422** Validation failed, or this task does not accept it

#### `GET /candidate/attempts/{attempt_id}/attachments/{file_id}/link`

`get_task_attachment_link` · **NEW** · **not called by the frontend yet**

Requires the candidate session. For the files in `attachments`, until the task is submitted. The link works for 5 minutes, for anyone who has it.

- **`data` of the answer:** 200: `FileLink`
- **Errors:** **404** Not found for this candidate. **409** Not a work task, already submitted, or the time is over. **503** File storage is not set up or not available

#### `POST /candidate/attempts/{attempt_id}/work-files`

`add_work_file` · **NEW** · **not called by the frontend yet**

Requires the candidate session. Send `multipart/form-data`. Up to 5 files of 10 MB each, and only the types in `accepted_extensions`.

- **Send:** `multipart/form-data` with `file`
- **`data` of the answer:** 201: `WorkFileRead`
- **Errors:** **403** Wrong origin. **404** Not found for this candidate. **409** Not a work task, already submitted, or the time is over, or there are already 5 files. **413** The file is larger than 10 MB. **415** This type of file is not accepted. **422** Validation failed, or this task does not accept files. **503** File storage is not set up or not available

#### `DELETE /candidate/attempts/{attempt_id}/work-files/{file_id}`

`remove_work_file` · **NEW** · **not called by the frontend yet**

Requires the candidate session. Only before submitting.

- **`data` of the answer:** 200: `EmptyData`
- **Errors:** **403** Wrong origin. **404** Not found for this candidate. **409** Not a work task, already submitted, or the time is over

#### `GET /applications/{application_id}/work-files/{file_id}/link`

`get_work_file_link` · **NEW** · **not called by the frontend yet**

Requires `candidates.read` or `candidates.review`. With only `candidates.review`, works for candidates of assigned campaigns. The link works for 5 minutes, for anyone who has it.

- **`data` of the answer:** 200: `FileLink`
- **Errors:** **403** No permission. **404** Not found in your organisation, or not assigned to you. **503** File storage is not set up or not available

### Code runs

#### `POST /candidate/attempts/{attempt_id}/run`

`run_code` · **CHANGED**

Requires the candidate session. Runs the code with the examples, or with `custom_input`, in a closed sandbox without internet. Then load `GET /candidate/attempts/{attempt_id}/runs/{run_id}` every second. It does not save the answer: use the answer API for that. One run at a time, and 200 for one test. The hidden tests run after submitting.

- **Send:** `RunRequest`
- **`data` of the answer:** 202: `RunRead`
- **Errors:** **403** Wrong origin. **404** Not found for this candidate. **409** Not a test, already submitted, the time is over, the last run is not finished, or all runs are used. **422** Validation failed, not a code question, or a language it does not offer. **503** Code cannot be run right now. Show the message

#### `GET /candidate/attempts/{attempt_id}/runs/{run_id}`

`get_code_run` · **NEW**

Requires the candidate session. Load it until `status` is not `running`.

- **`data` of the answer:** 200: `RunRead`
- **Errors:** **404** Not found for this candidate

### Candidate interview

#### `GET /candidate/attempts/{attempt_id}/interview`

`get_candidate_interview`

Requires the candidate cookie. Returns the questions so far and the current one, so the interview continues where it stopped. It counts as contact: after a lost connection of up to 10 minutes the lost time is added to `deadline_at`, and after that the state becomes `needs_team`. The browser speaks the questions itself.

- **`data` of the answer:** 200: `InterviewRead`
- **Errors:** **404** Not an interview of this candidate

#### `POST /candidate/attempts/{attempt_id}/turns/{turn_id}/answer`

`answer_interview_turn`

Requires the candidate cookie. Empty `text` skips the question. Sending the same `request_id` again adds nothing and returns the same next question, so it is safe to retry. After the deadline the current answer is still saved and the interview ends. `next` is null when it is over.

- **Send:** `TurnAnswerRequest`
- **`data` of the answer:** 200: `TurnAnswerResult`
- **Errors:** **403** Wrong origin. **404** Not an interview or question of this candidate. **409** The question is already answered, the interview is finished, it stopped and the company must decide, or the `request_id` was used for another question

#### `GET /applications/{application_id}/interview-window`

`get_interview_window`

Requires `candidates.read`, or `candidates.review` for candidates of assigned campaigns. `window` is null when no time was offered yet.

- **`data` of the answer:** 200: `WindowResult`
- **Errors:** **403** No permission. **404** Not found in your organisation, or not assigned to you

#### `PUT /applications/{application_id}/interview-window`

`set_interview_window`

Requires `candidates.update`. Creates or replaces the time, clears the candidate's request for another one, and sends an email unless `notify` is false. Sending the same times twice sends one email. It does not change the stage or the `version` of the application.

- **Send:** `WindowUpdate`
- **`data` of the answer:** 200: `WindowSaved`
- **Errors:** **403** No permission, or wrong origin. **404** Not found in your organisation, or not assigned to you. **409** Not in the interview stage, no AI interview for this candidate, already started or finished without a second try, the campaign is closed, or the person's data was deleted

#### `GET /applications/{application_id}/resume-questions`

`get_resume_questions` · **not called by the frontend yet**

Requires `candidates.update`. The questions that AI prepared for this person, on top of the must-ask questions that everyone gets. They need no approval, and can be changed or removed until the interview starts. AI prepares them when the interview time is set, or when a resume arrives after that. Includes expected points, so never show it to a candidate.

- **`data` of the answer:** 200: `ResumeQuestions`
- **Errors:** **403** No permission. **404** Not found in your organisation, or not assigned to you

#### `POST /applications/{application_id}/resume-questions/suggestions`

`suggest_resume_questions` · **not called by the frontend yet**

Requires `candidates.update`. New questions replace the old ones. When a person changed one, the answer is 409 with `data.needs_confirmation`: ask, then send `replace_edits=true`. Follow the job with `GET /background-jobs/{job_id}`, then load the questions again.

- **Query:** `replace_edits?: boolean`
- **`data` of the answer:** 202: `JobQueued`
- **Errors:** **403** No permission, or wrong origin. **404** Not found in your organisation, or not assigned to you. **409** The interview has started, it has no questions about the resume, there is no readable resume, or a person's changes would be lost

#### `PATCH /applications/{application_id}/resume-questions/{question_id}`

`update_resume_question` · **not called by the frontend yet**

Requires `candidates.update`. Not possible once the interview has started. A question about something personal, such as age, family, religion or health, is refused with 422.

- **Send:** `ResumeQuestionUpdate`
- **`data` of the answer:** 200: `ResumeQuestions`
- **Errors:** **403** No permission, or wrong origin. **404** Not found in your organisation, or not assigned to you. **409** The interview has started

#### `DELETE /applications/{application_id}/resume-questions/{question_id}`

`remove_resume_question` · **not called by the frontend yet**

Requires `candidates.update`. Not possible once the interview has started. The must-ask questions are still asked.

- **`data` of the answer:** 200: `ResumeQuestions`
- **Errors:** **403** No permission, or wrong origin. **404** Not found in your organisation, or not assigned to you. **409** The interview has started

### Voice interview

#### `POST /public/interview-invitations/open`

`open_interview_invitation`

Public: the token or the code is the only credential. Sets the interview cookie for 7 days. Works for people with and without a campaign. When it is refused, `data.reason` is `not_found`, `revoked` or `expired`.

- **Send:** `InvitationOpen`
- **`data` of the answer:** 200: `EmptyData`
- **Errors:** **403** The request did not come from the frontend. **404** Unknown, withdrawn or expired invitation. **429** Too many tries from this network in the last hour

#### `GET /candidate/voice-interview`

`get_voice_interview`

Requires the candidate cookie. Times, interviewers, notices and what will really be recorded. Use `server_now` for every countdown, not the clock of the computer.

- **`data` of the answer:** 200: `InterviewInfo`

#### `POST /candidate/voice-interview/consent`

`accept_voice_interview_consent`

Requires the candidate cookie. Nothing starts and nothing is recorded before this. In a campaign it also accepts the data notice and the monitoring notice that `consent` showed. Accepting twice changes nothing.

- **Send:** `ConsentCreate`
- **`data` of the answer:** 200: `EmptyData`
- **Errors:** **403** The request did not come from the frontend. **409** A notice has a newer version

#### `GET /candidate/voice-interview/session`

`get_voice_interview_session`

Requires the candidate cookie. Questions so far, the chat and whether the answers are handed in. It never contains marks, expected points or an assessment.

- **`data` of the answer:** 200: `SessionState`

#### `POST /candidate/voice-interview/session`

`join_voice_interview`

Requires the candidate cookie. Starts the interview on the first call and uses one interview credit. Later calls return the same room, so use it again after a lost connection or a reload. The token is short-lived and only opens this room. On 409, `data.reason` is `consent_needed`, `too_early`, `not_open`, `finished`, `stopped`, `text_only`, `started_in_writing`, `no_credits` or a reason of the campaign step.

- **`data` of the answer:** 200: `JoinDetails`
- **Errors:** **403** The request did not come from the frontend. **409** The interview cannot start now. See `data.reason`. **429** Too many requests from this network in the last hour. **503** The voice service is not available. Try again

#### `POST /candidate/voice-interview/events`

`add_voice_interview_events`

Requires the candidate cookie. Leaving the page, lost connections and devices. Each event has an ID from the page, so a repeated send adds nothing. Events never change a mark; a person looks at them. Ignored when no interview is running.

- **Send:** `BrowserEvents`
- **`data` of the answer:** 200: `EmptyData`
- **Errors:** **403** The request did not come from the frontend

#### `POST /candidate/voice-interview/end`

`end_voice_interview`

Requires the candidate cookie. Hands in the answers so far. During a call, send `candidate.end_requested` in the room first, so the interviewers can save the last answer; use this when that gets no reaction. Safe to repeat.

- **`data` of the answer:** 200: `EmptyData`
- **Errors:** **403** The request did not come from the frontend. **404** No interview was started

### Candidates

#### `POST /campaigns/{campaign_id}/uploads`

`check_candidate_upload`

Requires `candidates.create`. Adds nobody. Send the rows of the pasted text or CSV file as text, 1 to 1,000. Each row comes back as `ready`, or as `problem` with every problem in words. Name and email are required. All rows are for one job: send `job_id` when the campaign has more than one. A person already in this campaign, or with another application in progress in the organisation, is a `problem`: a person has one application in progress at a time.

- **Send:** `UploadRequest`
- **`data` of the answer:** 200: `UploadCheck`
- **Errors:** **403** No permission, or the request did not come from the frontend. **404** The campaign was not found in your organisation. **422** No rows, more than 1,000 rows, a value that is not text, or no job chosen

#### `POST /campaigns/{campaign_id}/uploads/confirm`

`confirm_candidate_upload`

Requires `candidates.create`. Send the same rows again. The server checks them once more, adds the good ones and skips the others. Each new person gets an email with a personal link. Sending the list twice adds nobody twice.

- **Send:** `UploadRequest`
- **`data` of the answer:** 200: `UploadResult`
- **Errors:** **403** No permission, or the request did not come from the frontend. **404** The campaign was not found in your organisation. **409** The campaign is not published, its closing date has passed, or someone in the list was added elsewhere at the same moment (nobody is added; check the list again). **422** No rows, more than 1,000 rows, a value that is not text, or no job chosen

#### `POST /campaigns/{campaign_id}/resumes`

`upload_candidate_resumes`

Requires `candidates.create`. Send `multipart/form-data` with up to 20 `files`, and repeat the request for more. A file belongs to the person whose email is its name, such as `meera@mail.example.pdf`. PDF or DOCX, up to 5 MB each. The answer is 200 even if some files were not saved, so check the `status` of each file. An earlier resume is replaced, and the match with the skills starts by itself. A person has one job in a campaign, so `job_id` only narrows the search.

- **Send:** `multipart/form-data` with `files`, `job_id?`
- **`data` of the answer:** 200: `ResumeUploadResult`
- **Errors:** **403** No permission, or the request did not come from the frontend. **404** The campaign was not found in your organisation. **422** No files, or more than 20

#### `GET /applications/{application_id}/resume`

`get_application_resume`

Requires `candidates.read`, or `candidates.review` for people in assigned campaigns. While `match_status` is `waiting`, ask again after a few seconds. The match is not part of any score.

- **`data` of the answer:** 200: `ResumeRead`
- **Errors:** **403** No permission. **404** Not found in your organisation, or not in a campaign you are assigned to, or the person has no resume

#### `GET /applications/{application_id}/resume/link`

`get_application_resume_link`

Requires `candidates.read`, or `candidates.review` for people in assigned campaigns. The link works for 5 minutes, for anyone who has it, so ask for a new one on each click. Every call is written to the history.

- **`data` of the answer:** 200: `FileLink`
- **Errors:** **403** No permission. **404** Not found in your organisation, or not in a campaign you are assigned to, or the person has no resume. **503** File storage is not set up or not available

#### `POST /applications/{application_id}/resume/match`

`match_application_resume`

Requires `candidates.update`. Use it when the match failed, or after the skills changed. The earlier result is removed at once. Follow the job, or read the resume until `match_status` is no longer `waiting`.

- **`data` of the answer:** 202: `JobQueued`
- **Errors:** **403** No permission, or the request did not come from the frontend. **404** Not found in your organisation, or not in a campaign you are assigned to, or the person has no resume

#### `POST /applications/{application_id}/accept-anyway`

`accept_application_anyway`

Requires `candidates.update`. For `not_met` and `unknown`. Saves the reason and who accepted. The rule result, the scores and the stage do not change. Sending it again replaces the reason.

- **Send:** `AcceptAnywayRequest`
- **`data` of the answer:** 200: `RuleOverrideRead`
- **Errors:** **403** No permission, or the request did not come from the frontend. **404** Not found in your organisation, or not in a campaign you are assigned to. **409** The person already meets every rule. **422** The reason needs at least 5 characters

### Direct candidates

#### `POST /resume-readings`

`start_resume_reading`

Requires `candidates.create`. Send `multipart/form-data` with one `file`: PDF or DOCX, up to 10 MB. The file is saved and read in the background, and nobody is added yet. Poll `GET /resume-readings/{reading_id}` until `status` is no longer `waiting`, then fill the form with `fields`. Send several requests for several resumes.

- **Send:** `multipart/form-data` with `file`
- **`data` of the answer:** 202: `ReadingQueued`
- **Errors:** **403** No permission for this action. **413** Larger than 10 MB. **415** Not a PDF or DOCX file. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `GET /resume-readings`

`list_resume_readings`

Requires `candidates.create`. For a screen with many resumes: repeat `ids`, such as `?ids=…&ids=…`, up to 50. Poll while any is `waiting`. IDs that are not found are left out.

- **Query:** `ids: string[]`
- **`data` of the answer:** 200: `ReadingList`
- **Errors:** **403** No permission for this action. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `GET /resume-readings/{reading_id}/preview`

`preview_resume_reading`

Requires `candidates.create`. A PDF comes as a link that opens in the browser, for an iframe; it works for 5 minutes, so ask again when it ends. A DOCX cannot be shown by the browser, so its text comes instead. Each preview is recorded in the history.

- **`data` of the answer:** 200: `ReadingPreview`
- **Errors:** **403** No permission for this action. **404** Not found in your organisation. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `GET /resume-readings/{reading_id}`

`get_resume_reading`

Requires `candidates.create`.

- **`data` of the answer:** 200: `ReadingRead`
- **Errors:** **403** No permission for this action. **404** Not found in your organisation. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `POST /candidates`

`add_direct_candidate` · **CHANGED**

Requires `candidates.create`. Needs a resume (`resume_reading_id`) or a LinkedIn or portfolio link, at least one skill and `consent: true`. A person has one application in progress in the organisation, from any channel. Nothing is sent to the person: invite them later from the profile.

- **Send:** `CandidateCreate`
- **`data` of the answer:** 201: `CandidateRead`
- **Errors:** **403** No permission for this action. **404** The resume reading was not found. **409** The person already has an application in progress: `message` says for which job, and `data.application_id` is that application; or the resume is still being read, or already used. **422** Validation failed. `data.errors` lists each `field` and `error`. Also when the job is missing or closed

#### `GET /candidates`

`list_all_candidates` · **CHANGED**

Requires `candidates.read`. People added directly and through campaigns. By default only those in progress; `include_closed` adds selected, rejected and withdrawn ones.

- **Query:** `search?: string | null`, `job_id?: string | null`, `campaign_id?: string | null`, `type?: CandidateType | null`, `stage?: Stage | null`, `include_closed?: boolean`, `sort?: ListSort`, `page?: number`, `page_size?: number`
- **`data` of the answer:** 200: `Page<CandidateListItem>`
- **Errors:** **403** No permission for this action. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `POST /candidates/bulk`

`add_direct_candidates`

Requires `candidates.create`. For several resumes read for one job. Each item has the same rules as adding one person. The answer is 200 even if some were not added: check `added` and `problem` of each item. Nothing is sent to the person: invite them later from the profile.

- **Send:** `BulkCreate`
- **`data` of the answer:** 200: `BulkResult`
- **Errors:** **403** No permission for this action. **422** Validation failed. `data.errors` lists each `field` and `error`. Also when the job is missing or closed

#### `POST /candidates/imports/check`

`check_candidate_import`

Requires `candidates.create`. Read the CSV or Excel file in the browser, and send its rows as text. Each row names its job by title. Saves nothing. Problems: `Needs name`, `Needs email`, `Needs job`, `Job not found`, `Job is closed`, `Already added` (in progress anywhere in the organisation), `Same email twice`, and `Could not read ...`.

- **Send:** `ImportRequest`
- **`data` of the answer:** 200: `ImportCheck`
- **Errors:** **403** No permission for this action. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `POST /candidates/imports/confirm`

`confirm_candidate_import`

Requires `candidates.create`. Send the same rows as to the check. The rows are checked again, and only the ready ones are added; `skipped_rows` says why the others were not. Nothing is sent to the person: invite them later from the profile.

- **Send:** `ImportRequest`
- **`data` of the answer:** 200: `ImportResult`
- **Errors:** **403** No permission for this action. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `GET /candidates/{application_id}`

`get_candidate_profile` · **CHANGED**

Requires `candidates.read`. `application_id` comes from the list. For people from a campaign the extra details are empty. The resume and its match are at `GET /applications/{application_id}/resume` and `.../resume/link`.

- **`data` of the answer:** 200: `CandidateRead`
- **Errors:** **403** No permission for this action. **404** Not found in your organisation. **422** Validation failed. `data.errors` lists each `field` and `error`

#### `PATCH /candidates/{application_id}`

`update_direct_candidate` · **CHANGED**

Requires `candidates.update`. Send only what changed. The job can change only before any test or interview, and the resume is then matched again. A new email means the invite must be sent again.

- **Send:** `CandidateUpdate`
- **`data` of the answer:** 200: `CandidateRead`
- **Errors:** **403** No permission for this action. **404** Not found in your organisation. **409** The person came through a campaign, the job can no longer change, or another candidate has the email. **422** Validation failed. `data.errors` lists each `field` and `error`. Also when the new job is missing or closed

#### `POST /candidates/{application_id}/interview`

`prepare_direct_interview` · **CHANGED**

Requires `candidates.update`. For someone added without a campaign. Copies the AI interview of a template with its questions and skills, and approves it in your name, so show the questions first (`GET /templates/{template_id}`). People of the same job and template get the same questions. Nothing is sent yet: next, offer a time with `POST /applications/{application_id}/decisions` and `move_forward`. It cannot be changed afterwards.

- **Send:** `InterviewFromTemplate`
- **`data` of the answer:** 200: `CandidateRead`
- **Errors:** **403** No permission for this action. **404** The candidate or the template was not found in your organisation. **409** Came through a campaign, is already decided, or already has one. **422** The template has no AI interview with questions

### Applications

#### `GET /campaigns/{campaign_id}/applications`

`list_applications` · **CHANGED**

Requires `candidates.read`, or `candidates.review` for campaigns the person is assigned to. Shows the score, open warnings and next action of each person. An interviewer who has not rated someone gets `score: null` and `marks_hidden: true` for them, and `sort=score` falls back to `newest` for interviewers. `needs_action` and `sort=score` look at the newest 5,000 matching people. The order is a recommendation, not a decision.

- **Query:** `search?: string | null`, `stage?: Stage | null`, `on_hold?: boolean | null`, `rule_result?: RuleResult | null`, `job_id?: string | null`, `source?: CandidateSource | null`, `candidate_type?: CandidateType | null`, `candidate_source?: CandidateSource | null`, `needs_action?: boolean | null`, `include_withdrawn?: boolean`, `sort?: ApplicationSort`, `page?: number`, `page_size?: number`
- **`data` of the answer:** 200: `Page<ApplicationItem>`
- **Errors:** **403** No permission, or the account or organisation is not active. **404** Not found in your organisation, or not assigned to you

#### `GET /campaigns/{campaign_id}/board`

`get_campaign_board` · **CHANGED**

Requires `candidates.read`. One column per stage with the same items as the list, newest first. A column holds at most 200; `total` counts everyone in the stage. People whose data was removed are left out.

- **Query:** `search?: string | null`, `job_id?: string | null`
- **`data` of the answer:** 200: `Board`
- **Errors:** **403** No permission, or the account or organisation is not active. **404** Not found in your organisation, or not assigned to you

#### `GET /campaigns/{campaign_id}/export`

`export_campaign`

Requires `candidates.read`. Returns the CSV text inside the usual JSON response; the browser saves it as a file. At most the newest 5,000 people, without those whose data was removed. The export is recorded in the audit log.

- **`data` of the answer:** 200: `CampaignExport`
- **Errors:** **403** No permission, or the account or organisation is not active. **404** Not found in your organisation, or not assigned to you

#### `GET /campaigns/{campaign_id}/jobs/{job_id}/compare`

`compare_applications` · **CHANGED** · **not called by the frontend yet**

Requires `candidates.read`. Two to four people who applied for the same job: scores, skills with the best quote, the AI recommendation and the team's ratings. The order is yours: nobody is ranked. Repeat `ids`, such as `?ids=…&ids=…`.

- **Query:** `ids: string[]`
- **`data` of the answer:** 200: `Comparison`
- **Errors:** **403** No permission, or the account or organisation is not active. **404** Not found in your organisation, or not assigned to you. **422** Not 2 to 4 people, or someone is not in this job

#### `GET /home/actions`

`list_home_actions` · **CHANGED**

Requires `candidates.read`, or `candidates.review` for campaigns the person is assigned to. Looks at published and paused campaigns. HR gets everyone whose next action belongs to the team. Interviewers get people to rate and warnings to check.

- **`data` of the answer:** 200: `HomeActions`
- **Errors:** **403** No permission, or the account or organisation is not active

#### `GET /applications/{application_id}`

`get_application` · **CHANGED**

Requires `candidates.read`, or `candidates.review` for campaigns the person is assigned to. Header, form details, next action, score with its parts, skills with the best quote, tries, requests to answer and what this person may do. Interviewers get no requests or approved help, and no marks before rating.

- **`data` of the answer:** 200: `ApplicationDetail`
- **Errors:** **403** No permission, or the account or organisation is not active. **404** Not found in your organisation, or not assigned to you

#### `GET /applications/{application_id}/answers`

`get_application_answers` · **CHANGED**

Requires `candidates.read`, or `candidates.review` for campaigns the person is assigned to. Every try, with `attempt.counted` on the one used for the score. For an interviewer who has not rated yet, `marks_hidden` is true and marks and correct options are null. Each opening is recorded in the history.

- **`data` of the answer:** 200: `ApplicationAnswers`
- **Errors:** **403** No permission, or the account or organisation is not active. **404** Not found in your organisation, or not assigned to you

#### `GET /applications/{application_id}/warnings`

`list_application_warnings` · **CHANGED**

Requires `candidates.read`, or `candidates.review` for campaigns the person is assigned to. What the browser noticed, with the candidate's explanation and the team's review. A warning is not proof and never changes a mark.

- **`data` of the answer:** 200: `WarningList`
- **Errors:** **403** No permission, or the account or organisation is not active. **404** Not found in your organisation, or not assigned to you

#### `GET /applications/{application_id}/ratings`

`list_application_ratings`

Requires `candidates.read`, or `candidates.review` for campaigns the person is assigned to. An interviewer sees nobody's ratings and no AI levels until their own ratings are submitted.

- **`data` of the answer:** 200: `ApplicationRatings`
- **Errors:** **403** No permission, or the account or organisation is not active. **404** Not found in your organisation, or not assigned to you

#### `GET /applications/{application_id}/notes`

`list_application_notes`

Requires `candidates.read`, or `candidates.review` for campaigns the person is assigned to. Newest first. Candidates never see them.

- **Query:** `page?: number`, `page_size?: number`
- **`data` of the answer:** 200: `Page<NoteRead>`
- **Errors:** **403** No permission, or the account or organisation is not active. **404** Not found in your organisation, or not assigned to you

#### `GET /applications/{application_id}/decisions`

`list_application_decisions` · **CHANGED**

Requires `candidates.read`. Newest first, with the reason and who decided.

- **Query:** `page?: number`, `page_size?: number`
- **`data` of the answer:** 200: `Page<DecisionRead>`
- **Errors:** **403** No permission, or the account or organisation is not active. **404** Not found in your organisation, or not assigned to you

#### `GET /applications/{application_id}/history`

`list_application_history`

Requires `candidates.read`. Newest first, from the audit log: changes to the application and its tries, and who opened the answers.

- **Query:** `page?: number`, `page_size?: number`
- **`data` of the answer:** 200: `Page<HistoryItem>`
- **Errors:** **403** No permission, or the account or organisation is not active. **404** Not found in your organisation, or not assigned to you

#### `PUT /applications/{application_id}/reviewed`

`set_application_reviewed` · **not called by the frontend yet**

Requires `candidates.update`. A label for the team that someone read the report. It is not a decision and never changes the stage.

- **Send:** `ReviewedUpdate`
- **`data` of the answer:** 200: `ReviewedRead`
- **Errors:** **403** No permission, or the account or organisation is not active. **404** Not found in your organisation, or not assigned to you

#### `POST /applications/{application_id}/recommendation`

`request_recommendation` · **not called by the frontend yet**

Requires `reports.create`. AI recommends by itself after the last round. Use this when `recommendation.is_outdated` is true, or to get one earlier. It replaces the old one and never changes the stage: a person decides. Follow the job with `GET /background-jobs/{job_id}`, then load the candidate again.

- **`data` of the answer:** 202: `JobQueued`
- **Errors:** **403** No permission, or the account or organisation is not active. **404** Not found in your organisation, or not assigned to you. **409** The candidate has not finished a round yet

### Reviews

#### `POST /applications/{application_id}/ratings`

`rate_application`

Requires `candidates.read` or `candidates.review`. With only `candidates.review`, works for candidates of assigned campaigns. Everybody must also be assigned to the campaign. Send one rating for each skill. Ratings are final. Possible after the candidate finished at least one step. An interviewer sees the marks afterwards.

- **Send:** `RatingsRequest`
- **`data` of the answer:** 201: `RatingsResult`
- **Errors:** **403** No permission, not assigned to this campaign, or wrong origin. **404** Not found in your organisation, or not assigned to you. **409** Already rated, no finished step, or the data was deleted. **422** Validation failed, or not exactly one rating for each skill

#### `POST /applications/{application_id}/notes`

`add_application_note`

Requires `candidates.read` or `candidates.review`. With only `candidates.review`, works for candidates of assigned campaigns. The candidate never sees it.

- **Send:** `NoteRequest`
- **`data` of the answer:** 201: `NoteResult`
- **Errors:** **403** No permission, or wrong origin. **404** Not found in your organisation, or not assigned to you. **409** The candidate's data was deleted

#### `POST /applications/{application_id}/decisions`

`decide_application` · **CHANGED**

Requires `reports.decide`. The only way to change a stage. `move_forward` opens the next step that is not finished and not left out; the interview needs `window`. Every outcome except `hold` ends a hold. The candidate gets an email, except for `hold` and `end_hold`, and never sees the reason. If the 409 has `data.needs_confirmation`, show `data.unchecked_warnings` and `data.score_status`, then send again with `confirm: true`. If it has `data.version`, someone else was first: load the candidate again.

- **Send:** `DecisionRequest`
- **`data` of the answer:** 201: `DecisionResult`
- **Errors:** **403** No permission, or wrong origin. **404** Not found in your organisation, or not assigned to you. **409** Old version, already decided, confirmation needed, a step is still running, no step left, campaign closed (moving forward), or data deleted. **422** Validation failed, or `window` is missing for the interview

#### `POST /campaigns/{campaign_id}/applications/bulk`

`decide_applications_in_bulk` · **CHANGED**

Requires `reports.decide`. Each person is handled separately, so some can succeed while others do not: always read `data.items`. `move_forward` works only when all selected people wait for the same next step; otherwise nobody is moved. Uses each person's current version.

- **Send:** `BulkDecisionRequest`
- **`data` of the answer:** 200: `BulkDecisionResult`
- **Errors:** **403** No permission, or wrong origin. **404** Not found in your organisation, or not assigned to you. **409** Moving forward: different next steps, or the campaign is closed. **422** Validation failed, or `window` is missing for the interview

#### `DELETE /notes/{note_id}`

`delete_application_note`

Requires `candidates.read` or `candidates.review`. With only `candidates.review`, works for candidates of assigned campaigns. Someone else's note gives 404.

- **`data` of the answer:** 200: `EmptyData`
- **Errors:** **403** No permission, or wrong origin. **404** Not found, or not your note

#### `POST /warnings/{warning_id}/review`

`review_warning`

Requires `candidates.read` or `candidates.review`. With only `candidates.review`, works for candidates of assigned campaigns. `concern` needs a note. Can be changed later. Never changes a mark or a stage.

- **Send:** `WarningReviewRequest`
- **`data` of the answer:** 200: `WarningReviewResult`
- **Errors:** **403** No permission, or wrong origin. **404** Not found in your organisation, or not assigned to you. **409** The candidate's data was deleted. **422** Validation failed, or the note is missing for `concern`

#### `PATCH /marks/{mark_id}`

`change_mark`

Requires `candidates.update`. The first value stays in `first_score`. Scores are calculated when read, so load the candidate again afterwards.

- **Send:** `MarkChangeRequest`
- **`data` of the answer:** 200: `MarkChangeResult`
- **Errors:** **403** No permission, or wrong origin. **404** Not found in your organisation, or not assigned to you. **409** Already selected or rejected, or the data was deleted

#### `POST /applications/{application_id}/leave-out`

`leave_step_out`

Requires `candidates.update`. The step no longer counts in the score. The stage does not change: decide next. A session that waits for the team is ended. Sends no message.

- **Send:** `LeaveOutRequest`
- **`data` of the answer:** 201: `LeaveOutResult`
- **Errors:** **403** No permission, or wrong origin. **404** Not found in your organisation, or not assigned to you. **409** Already left out, finished, running now, the last step that counts, already decided, or data deleted

#### `DELETE /applications/{application_id}/leave-out/{step_id}`

`put_step_back`

Requires `candidates.update`. Possible until the candidate is selected or rejected.

- **`data` of the answer:** 200: `LeaveOutResult`
- **Errors:** **403** No permission, or wrong origin. **404** Not found, or the step is not left out. **409** Already selected or rejected, or the data was deleted

#### `POST /applications/{application_id}/second-try`

`offer_second_try`

Requires `candidates.update`. The latest try must be finished or in `needs_team`; a stopped one is ended first. The step can be an earlier one than the current stage. The interview needs `window`. The candidate gets an email. The latest finished try counts, and earlier ones stay visible.

- **Send:** `SecondTryRequest`
- **`data` of the answer:** 201: `SecondTryResult`
- **Errors:** **403** No permission, or wrong origin. **404** Not found in your organisation, or not assigned to you. **409** Not started or still running, left out, a second try is already open, campaign closed, already decided, or data deleted. **422** Validation failed, or `window` is missing for the interview

#### `POST /attempts/{attempt_id}/continue`

`continue_attempt`

Requires `candidates.update`. Only for an attempt in `needs_team`. The clock stays paused until the candidate is back, for up to 24 hours, and then at least 5 minutes are left. Emails a new personal link. Works in every campaign status.

- **`data` of the answer:** 200: `AttemptResult`
- **Errors:** **403** No permission, or wrong origin. **404** Not found in your organisation, or not assigned to you. **409** Not waiting for the team, already decided, or data deleted

#### `POST /attempts/{attempt_id}/end`

`end_attempt`

Requires `candidates.update`. Only for an attempt in `needs_team`. The answers given count, and marking starts in the background.

- **`data` of the answer:** 200: `AttemptResult`
- **Errors:** **403** No permission, or wrong origin. **404** Not found in your organisation, or not assigned to you. **409** Not waiting for the team, already decided, or data deleted

### Messages

#### `GET /messages`

`list_messages` · **CHANGED**

Requires `candidates.read`. Newest first. When email is not set up, this is where the team reads what would have been sent (`simulated`).

- **Query:** `status?: MessageStatus | null`, `application_id?: string | null`, `campaign_id?: string | null`, `page?: number`, `page_size?: number`
- **`data` of the answer:** 200: `Page<MessageRead>`
- **Errors:** **403** No permission, the account or organisation is not active, or wrong origin

#### `POST /messages/{message_id}/resend`

`resend_message`

Requires `candidates.update`. For a message that is `failed` or `simulated`, or stays `queued` because the worker stopped. One that still waits is not sent twice. An email with a personal link gets a new link. Read the result from `GET /background-jobs/{job_id}` or the message's status.

- **`data` of the answer:** 202: `JobQueued`
- **Errors:** **403** No permission, the account or organisation is not active, or wrong origin. **404** Not found in your organisation. **409** Already sent, being sent, or the person's data was deleted

#### `POST /applications/{application_id}/personal-link`

`create_personal_link`

Requires `candidates.update`. For when the email did not arrive or email is not set up. Whoever has the link can act as this candidate. Links sent earlier keep working.

- **`data` of the answer:** 201: `PersonalLink`
- **Errors:** **403** No permission, the account or organisation is not active, or wrong origin. **404** Not found in your organisation. **409** The person's data was deleted

#### `POST /applications/{application_id}/message-preview`

`preview_message` · **CHANGED**

Requires `candidates.update` or `reports.decide`. Saves and sends nothing. For an interview message, send the times that are chosen on the screen; without them the saved time is used, if there is one.

- **Send:** `MessagePreviewRequest`
- **`data` of the answer:** 200: `MessagePreview`
- **Errors:** **403** No permission, the account or organisation is not active, or wrong origin. **404** Not found in your organisation. **409** The person's data was deleted

### Candidate requests

#### `POST /help-requests/{request_id}/reply`

`reply_to_help_request`

Requires `candidates.update`. Changes what the request allows and emails the candidate. Extra time counts only for steps that start later. After `talk`, the request can still be approved or arranged.

- **Send:** `HelpReply`
- **`data` of the answer:** 200: `HelpRequestRead`
- **Errors:** **403** No permission, the account or organisation is not active, or wrong origin. **404** Not found in your organisation. **409** Already answered, or the person's data was deleted. **422** Validation failed, or `approve` was sent for a human interview

#### `GET /deletion-requests`

`list_deletion_requests`

Only for the organisation's owner. Newest first.

- **Query:** `status?: DeletionStatus | null`, `page?: number`, `page_size?: number`
- **`data` of the answer:** 200: `Page<DeletionRequestRead>`
- **Errors:** **403** No permission, the account or organisation is not active, or wrong origin

#### `POST /deletion-requests/{request_id}/complete`

`complete_deletion_request`

Only for the organisation's owner. **Cannot be undone.** Removes the name, contact and form details, resume, answers, marks, warnings, ratings, notes, reasons and messages of this application, and stops its personal links. The stage, the decisions and the counts stay. The person gets one last email. When `resume_deleted` is `false`, send the same request again to remove the file.

- **`data` of the answer:** 200: `DeletionResult`
- **Errors:** **403** No permission, the account or organisation is not active, or wrong origin. **404** Not found in your organisation

### Voice interview results

#### `POST /applications/{application_id}/voice-invitation`

`create_voice_invitation` · **not called by the frontend yet**

Requires `candidates.update`. Returns the link and the code once; only their hashes are saved. An earlier invitation stops working. In a campaign the offered interview time and the minutes of the step are used. Without a campaign, send `starts_at` and `ends_at`, and pass the link on yourself: Verviq cannot email these people yet.

- **Send:** `InvitationCreate`
- **`data` of the answer:** 200: `InvitationCreated`
- **Errors:** **403** No permission. **404** Not found in your organisation, or not assigned to you. **409** Not possible now. `data.reason` says why

#### `GET /applications/{application_id}/voice-invitation`

`get_voice_invitation` · **not called by the frontend yet**

Requires `candidates.read`, or `candidates.review` for assigned campaigns. `invitation` is null when there is none.

- **`data` of the answer:** 200: `InvitationResult`
- **Errors:** **403** No permission. **404** Not found in your organisation, or not assigned to you

#### `POST /applications/{application_id}/voice-invitation/revoke`

`revoke_voice_invitation` · **not called by the frontend yet**

Requires `candidates.update`. The link and the code stop working.

- **`data` of the answer:** 200: `EmptyData`
- **Errors:** **403** No permission. **404** Not found in your organisation, or not assigned to you. **409** The interview is going on

#### `GET /applications/{application_id}/voice-interviews`

`list_voice_interviews` · **not called by the frontend yet**

Requires `candidates.read`, or `candidates.review` for assigned campaigns. `status` and `end_reason` tell a finished interview apart from one that broke off.

- **`data` of the answer:** 200: `SessionList`
- **Errors:** **403** No permission. **404** Not found in your organisation, or not assigned to you

#### `GET /voice-interviews/{session_id}/transcript`

`get_voice_transcript` · **not called by the frontend yet**

Requires `candidates.read`, or `candidates.review` for assigned campaigns. Each call is written to the audit log.

- **`data` of the answer:** 200: `TranscriptRead`
- **Errors:** **403** No permission. **404** Not found in your organisation, or not assigned to you

#### `GET /voice-interviews/{session_id}/events`

`list_voice_events` · **not called by the frontend yet**

Requires `candidates.read`, or `candidates.review` for assigned campaigns. Only events of type `integrity` can be reviewed. They are notes for a person, not proof of anything, and they never change a mark.

- **`data` of the answer:** 200: `EventList`
- **Errors:** **403** No permission. **404** Not found in your organisation, or not assigned to you

#### `PUT /voice-interviews/{session_id}/events/{event_id}/review`

`review_voice_event` · **not called by the frontend yet**

Requires `candidates.read`, or `candidates.review` for assigned campaigns. Changes no mark and no stage.

- **Send:** `EventReview`
- **`data` of the answer:** 200: `EventRead`
- **Errors:** **403** No permission. **404** Not found in your organisation, or not assigned to you

#### `GET /voice-interviews/{session_id}/evaluation`

`get_voice_evaluation` · **not called by the frontend yet**

Requires `candidates.read`, or `candidates.review` for assigned campaigns. Made after the interview by a separate job. Poll while `status` is `processing`. It gives levels with exact quotes, not a hiring advice.

- **`data` of the answer:** 200: `EvaluationResult`
- **Errors:** **403** No permission. **404** Not found in your organisation, or not assigned to you

#### `POST /voice-interviews/{session_id}/evaluation`

`request_voice_evaluation` · **not called by the frontend yet**

Requires `candidates.update`. For an assessment that failed, or for the answers of an interview that broke off.

- **`data` of the answer:** 202: `EvaluationResult`
- **Errors:** **403** No permission. **404** Not found in your organisation, or not assigned to you. **409** The assessment starts when the interview has ended

### Interview recordings

#### `GET /applications/{application_id}/recordings`

`list_interview_recordings` · **not called by the frontend yet**

Requires `candidates.read`, or `candidates.review` for assigned campaigns. The list is empty when nothing was recorded. A failed recording is listed with its `error_code`.

- **`data` of the answer:** 200: `RecordingList`
- **Errors:** **403** Needs `candidates.read` or `candidates.review`. **404** Not found in your organisation, or not assigned to you

#### `POST /applications/{application_id}/recordings/{recording_id}/link`

`create_recording_link` · **not called by the frontend yet**

Requires `candidates.read`, or `candidates.review` for assigned campaigns. The link stops working after a few minutes, so ask for a new one each time. Each call is written to the audit log.

- **`data` of the answer:** 200: `PlaybackLink`
- **Errors:** **403** Needs `candidates.read` or `candidates.review`. **404** Not found in your organisation, or not assigned to you. **409** This recording is not ready yet

### Analytics

#### `GET /analytics/dashboard`

`get_dashboard` · **CHANGED**

Needs `dashboard.read`. Without `campaigns.read`, only campaigns the person is assigned to are counted. The filters change `candidates`, `on_hold`, `stages` and `recent_interviews`. Days are in the organisation's timezone.

- **Query:** `from?: string | null`, `to?: string | null`, `job_id?: string | null`
- **`data` of the answer:** 200: `Dashboard`
- **Errors:** **400** The start date must not be after the end date. **403** No permission, or the account or organisation is not active

#### `GET /analytics/campaigns/{campaign_id}`

`get_campaign_analytics` · **CHANGED**

Needs `dashboard.read`, and `campaigns.read` or an assignment to the campaign. Average scores also need `candidates.read`. People whose data was deleted are not counted.

- **Query:** `from?: string | null`, `to?: string | null`, `job_id?: string | null`
- **`data` of the answer:** 200: `CampaignAnalytics`
- **Errors:** **400** The start date must not be after the end date. **403** No permission, or the account or organisation is not active. **404** Not found in your organisation


## 13. All types

As TypeScript, made from the backend's own schema. `NEW` marks a field that was added. For text, "min" and "max length" are characters.

```ts
type Page<T> = { items: T[]; total: number; page: number; page_size: number };
type EmptyData = Record<string, never>;

type AcceptAnywayRequest = {
  reason: string; // min length 5, max length 2000. Shown to the team, never to the candidate
};

type ActionCode = 'answer_request' | 'session_stopped' | 'new_time_requested' | 'missed_time' | 'set_interview_time' | 'review_application' | 'add_ratings' | 'check_warnings' | 'mark_answers' | 'next_step' | 'final_decision' | 'second_try_open' | 'step_running' | 'step_waiting' | 'decided' | 'withdrawn';

type ActionOwner = 'team' | 'candidate' | 'nobody';

type AllowedActions = {
  can_decide: boolean; // Move, hold, select or reject
  can_rate: boolean; // Assigned, a step is finished, not rated yet and nobody decided
  can_change_marks: boolean;
  can_update: boolean; // Set a time, leave a step out, offer a second try, answer requests
  can_complete_deletion: boolean; // Owner, with an open request
  next_step: StepRef | null; // What `move_forward` opens; null when no step is left
};

type AnswerSave = ChoiceAnswer | TextAnswer | CodeAnswer;

type AnswerSaved = {
  question_id: string;
  saved_at: string; // ISO time
};

type AnswerSource = 'must_ask' | 'resume' | 'follow_up' | 'own_answer' | 'ai_live' | 'team';

type ApplicationAnswers = {
  marks_hidden: boolean; // True for an interviewer who has not rated yet: show `Rate first, then see the AI scores`
  attempts: AttemptAnswers[]; // Every try, oldest first
};

type ApplicationDetail = {
  id: string;
  campaign_id: string;
  campaign_name: string;
  campaign_status: CampaignStatus;
  job: JobBrief; // The job they applied for
  name: string;
  email: string;
  phone: string;
  degree: string;
  graduation_year: number | null;
  marks_percent: number | null;
  experience_years: number | null;
  location: string;
  type: CandidateType; // `CAMPAIGN`: applied inside a campaign. `NORMAL`: without one
  source: CandidateSource; // Where this application came from
  candidate_type: CandidateType; // How the person was first added. Later applications do not change it
  candidate_source: CandidateSource; // Where the person first came from. It does not change either
  applied_at: string; // ISO time
  data_notice_accepted_at: string | null; // ISO time. Null for an uploaded person who has not accepted it yet
  withdrawn_at: string | null; // ISO time. Personal data was removed
  stage: Stage; // Has the name of the kind of round they are in
  current_step: StepRef | null; // NEW. The round they are in now
  on_hold: boolean;
  version: number; // Send it back with a decision
  rule: ReportRuleRead;
  support: Support | null; // Approved help. Null for interviewers
  next_action: NextAction;
  marks_hidden: boolean; // True for an interviewer who has not rated yet: show `Rate first, then see the AI scores`
  score: ScoreSummary | null; // Null when `marks_hidden` is true
  steps: StepResult[]; // `Why this score`, also left-out steps
  skills: SkillFinding[]; // Empty when `marks_hidden` is true
  recommendation: RecommendationRead | null; // Null when `marks_hidden` is true, or while there is none
  recommendation_job: BackgroundJobJobRead | null; // The latest request to AI, or null. Always null for interviewers
  warnings_to_check: number;
  reviewed_at: string | null; // ISO time. When a teammate marked the report as read. Not a decision
  reviewed_by: string | null; // Name of that teammate
  attempts: ReportAttemptRead[]; // Every try, oldest first
  requests: TeamRequest[]; // For the top of the page, open ones first. Empty for interviewers
  window: ReportWindowRead | null; // When they can join the interview
  second_tries: SecondTryRead[]; // Offered and not used yet
  allowed: AllowedActions;
  previous_id: string | null; // The next newer candidate
  next_id: string | null; // The next older candidate
};

type ApplicationItem = {
  id: string;
  name: string;
  email: string;
  job: JobBrief; // The job they applied for
  applied_at: string; // ISO time
  type: CandidateType; // `CAMPAIGN`: applied inside a campaign. `NORMAL`: without one
  source: CandidateSource; // Where this application came from
  candidate_type: CandidateType; // How the person was first added. Later applications do not change it
  candidate_source: CandidateSource; // Where the person first came from. It does not change either
  stage: Stage; // Has the name of the kind of round they are in
  current_step: StepRef | null; // NEW. The round they are in now. Null before the first one and after the decision
  on_hold: boolean;
  version: number; // Send it back with a decision
  rule_result: RuleResult;
  withdrawn: boolean; // Personal data was removed on request
  has_resume: boolean;
  resume_match_score: number | null; // 0 to 100, not part of the score. Always null for interviewers
  score: ScoreSummary | null; // Null when `marks_hidden` is true
  marks_hidden: boolean; // True for an interviewer who has not rated yet: show `Rate first, then see the AI scores`
  warnings_to_check: number;
  next_action: NextAction;
};

type ApplicationRatings = {
  marks_hidden: boolean; // True for an interviewer who has not rated yet: show `Rate first, then see the AI scores`
  has_rated: boolean; // Whether the signed-in person has rated
  can_rate: boolean;
  skills: SkillLevel[];
  people: PersonRatings[]; // Empty for an interviewer who has not rated yet
};

type ApplicationSort = 'newest' | 'score';

type ApplyResult = {
  status: ApplyStatus; // `created`: open the candidate's page. `check_email`: this email already applied for this job, so only a link was sent and nobody is logged in
  resume_saved: boolean | null; // `false`: the application was saved, but the resume was not. Null when no resume was sent, or with `check_email`
};

type ApplyStatus = 'created' | 'check_email';

type ApprovalCreate = {
  updated_at?: string | null; // ISO time. `setup.updated_at` as received, so that nobody approves a change they have not seen. Without it the saved version is approved
};

type ApprovalPart = 'skills' | 'rules' | 'steps';

type ApprovalRead = {
  part: ApprovalPart;
  approved_by: PersonRead;
  approved_at: string; // ISO time
};

type ApproveAllRequest = {
  ids: string[]; // min items 1, max items 50. The drafts the person has read. Others stay drafts
};

type ApprovedQuestions = {
  campaign_updated_at: string; // ISO time. The campaign's new `updated_at`. Send this one with the next change of the setup
  approved_ids: string[]; // Questions approved now. IDs that were no longer drafts are left out
};

type Attachment = {
  id: string; // From `POST /files` with the kind `task_file`
  filename?: string; // Set by the server. What you send is ignored
  mime_type?: string; // Set by the server. What you send is ignored
  size?: number; // default 0. In bytes. Set by the server. What you send is ignored
};

type AttemptAnswers = {
  attempt: ReportAttemptRead;
  test_answers: TestAnswerRead[]; // Empty for an interview
  turns: ReportTurnRead[]; // Empty for a test
  skills_not_reached: SkillRef[]; // Interview: skills of this round without an answer. Empty for a test, and until it is finished
  not_asked: NotAskedQuestion[]; // Must-ask questions of an ended interview that were never asked. Show `Not asked`, never a zero
  criteria: CriterionRead[]; // NEW. Only for a work task. Empty for a test and an interview
  work: WorkRead | null; // NEW. Work task: what was handed in. Open a file with `GET /applications/{application_id}/work-files/{file_id}/link`
  project_result: ProjectResult | null; // NEW. Work task with a project: the hidden tests. Null before they ran, without hidden tests, or while marks are hidden. Open the program with `POST /applications/{application_id}/attempts/{attempt_id}/project/preview`
};

type AttemptMode = 'voice' | 'text';

type AttemptRead = {
  id: string;
  step_id: string;
  kind: StepKind;
  number: number; // 1 for the first try, 2 for a second try
  state: AttemptState; // `dropped`: the interview is paused until the next contact. `needs_team`: a person decides what happens
  mode: AttemptMode;
  monitoring: Monitoring; // Which warning types can be sent
  started_at: string; // ISO time
  deadline_at: string; // ISO time. End of the time, on the server's clock
  server_now: string; // ISO time. Use the difference with the computer's clock for the countdown and for `happened_at` of warnings
  submitted_at: string | null; // ISO time
  questions: CandidateQuestion[]; // In this person's own order, the same after a reload. Only for a test that is still running. Every other kind has its own API: `GET /candidate/attempts/{attempt_id}` with `/interview` or `/work-task`
  answers: SavedAnswer[]; // Saved answers of a test that is still running
};

type AttemptResult = {
  id: string;
  application_id: string;
  step_id: string;
  state: AttemptState;
  deadline_at: string; // ISO time. End of the time limit
};

type AttemptStart = {
  mode?: AttemptMode; // default "text". Only for the interview. The rest, and a person with approved text only, always get `text`
};

type AttemptState = 'open' | 'dropped' | 'needs_team' | 'submitted';

type AttemptStepNotice = {
  step_id: string;
  kind: StepKind;
  version: number; // Send it back when accepting
  monitoring: Monitoring; // What is checked for this person. `screen` when camera checks were switched off for them
  notice: Notice; // Title and lists to show, as plain text
  accepted: boolean; // True when this version is already accepted
};

type AttemptSummary = {
  id: string;
  step_id: string;
  kind: StepKind;
  number: number; // 1 for the first try, 2 for a second try
  state: AttemptState; // `dropped`: the interview is paused until the next contact. `needs_team`: a person decides what happens
  mode: AttemptMode;
  monitoring: Monitoring; // Which warning types can be sent
  started_at: string; // ISO time
  deadline_at: string; // ISO time. End of the time, on the server's clock
  server_now: string; // ISO time. Use the difference with the computer's clock for the countdown and for `happened_at` of warnings
  submitted_at: string | null; // ISO time
};

type Availability = 'open' | 'not_open' | 'paused' | 'closed';

type BackgroundJobJobRead = {
  id: string;
  kind: string; // Type of work, such as `resume_match`
  subject_type: string; // What `subject_id` is, such as `campaign`
  subject_id: string;
  status: BackgroundJobJobStatus; // `done` and `failed` are final. After a failed try that can be repeated, it goes back to `queued`
  error_code: string; // Why the latest try failed, or empty
  created_at: string; // ISO time
  started_at: string | null; // ISO time
  finished_at: string | null; // ISO time
};

type BackgroundJobJobStatus = 'queued' | 'running' | 'done' | 'failed';

type Board = {
  columns: BoardColumn[]; // In order, one for each kind of round. `current_step` of a person says which round of that kind
};

type BoardColumn = {
  stage: Stage;
  total: number; // Everyone in this stage
  items: ApplicationItem[]; // The newest, at most 200
};

type BrowserEvent = 'page_hidden' | 'page_visible' | 'window_blurred' | 'fullscreen_left' | 'connection_lost' | 'connection_back' | 'microphone_blocked' | 'camera_blocked' | 'device_removed' | 'screen_share_started' | 'screen_share_stopped';

type BrowserEventCreate = {
  id: string; // Made by the page, so sending twice is safe
  kind: BrowserEvent;
  at: string; // ISO time
  seconds?: number | null; // min 0, max 86400
  is_sharing?: boolean; // default false. The screen was shared then
};

type BrowserEvents = {
  events: BrowserEventCreate[]; // min items 1, max items 50
};

type BulkAction = 'move_forward' | 'hold' | 'reject';

type BulkCreate = {
  job_id: string;
  items: CandidateFields[]; // min items 1, max items 50
};

type BulkDecisionRequest = {
  ids: string[]; // min items 1, max items 200. Application IDs
  action: BulkAction;
  reason: string; // min length 5, max length 2000. Saved for each person. Never sent to them
  confirm?: boolean; // default false. Needed to reject people with unchecked warnings or without a complete score
  window?: WindowInput | null; // Required only when the next step is the interview, else ignored
};

type BulkDecisionResult = {
  items: ReviewBulkItemResult[]; // In the order of `ids`
  succeeded: number;
  failed: number;
};

type BulkResult = {
  items: DirectCandidateBulkItemResult[];
  added: number;
  skipped: number;
};

type CampaignAnalytics = {
  campaign_id: string;
  has_candidates: boolean; // False: show an empty page
  funnel: Funnel;
  stages: StageCounts; // Where people are now
  completion_rate: number | null; // Completed divided by invited, in percent. Null when nobody was invited
  steps: StepAnalytics[]; // One for each kind of round
  rounds: RoundAnalytics[]; // NEW. Every round, job by job
  marks_hidden: boolean; // True for people who cannot see all candidates: an average could tell them the mark of one person
  scored: number | null; // Candidates with a complete score
  average_score: number | null; // 0 to 100, of the scored candidates
  score_ranges: ScoreRange[]; // Empty when marks are hidden
  truncated: boolean; // True: only the newest 5,000 candidates are included
};

type CampaignCreate = {
  template?: CampaignTemplate; // default "blank". Leave it out. A template is now chosen for each job, with `POST /campaigns/{campaign_id}/jobs/from-template`
};

type CampaignExport = {
  filename: string;
  content: string; // CSV text. Save it as a UTF-8 file in the browser. Cells that a spreadsheet could run as a formula start with `'`
  rows: number;
  truncated: boolean; // True: only the newest 5,000 are included
};

type CampaignJobDetail = {
  job_id: string;
  title: string; // Can be empty while a draft
  description: string; // Plain text. Never show it as HTML
  industry: string; // Can be empty
  requirements: string[]; // What a person must have
  department: string;
  employment_type: EmploymentType | null;
  experience_min: number | null; // Years
  experience_max: number | null; // Years
  openings: number; // People to hire for this job in this campaign
  status: CampaignJobStatus; // `inactive`: nobody new can apply for it in this campaign
  job_status: JobStatus;
  can_edit: boolean; // False when someone applied for the job or another campaign uses it. Openings and status can still change
  can_edit_title: boolean; // True also after someone applied. False when another campaign uses the job
  steps: StepRead[]; // What people do for this job, in order
};

type CampaignJobInput = {
  job_id?: string | null; // A job that already exists, from this or another campaign. Then send only the details that changed
  title?: string; // max length 255
  description?: string; // max length 20000
  industry?: string; // max length 200. AI uses the organisation's industry when it is empty
  requirements?: string[]; // max items 20. What a person must have. AI makes these must-have skills
  department?: string; // max length 100
  employment_type?: EmploymentType | null;
  experience_min?: number | string | null; // min 0, max 60
  experience_max?: number | string | null; // min 0, max 60
  openings?: number; // default 1. min 1, max 100000. For this campaign
  status?: CampaignJobStatus; // default "active"
};

type CampaignJobStatus = 'active' | 'inactive';

type CampaignListItem = {
  id: string;
  name: string; // Can be empty while a draft
  template: CampaignTemplate;
  jobs: JobBrief[]; // In order, also inactive ones
  openings: number; // All active jobs together
  opens_on: string | null; // YYYY-MM-DD. In the organisation's timezone
  closes_on: string | null; // YYYY-MM-DD. In the organisation's timezone
  status: CampaignStatus;
  setup_step: number; // Setup screen a draft reopens at, 0 to 4
  candidate_count: number; // Applications, without those whose data was deleted. Someone who applied for two jobs counts twice
  created_at: string; // ISO time
};

type CampaignNotice = {
  data_notice: Notice; // Read before applying
  steps: CampaignStepNotice[]; // Read before each step of this job starts
};

type CampaignProgress = {
  applied: number; // All applications. Someone who applied for two jobs counts twice
  tested: number | null; // People who finished an online test, whatever happened later. Null when no job has a test
  interviewed: number | null; // People who finished an AI interview, whatever happened later. Null when no job has an interview
  selected: number;
  on_hold: number; // People on hold who are not decided yet
  stages: StageCounts; // Where people are now
  sources: Record<string, number>; // Where people come from. Every source is there, also with 0
  jobs: JobCount[]; // In order, also inactive ones
};

type CampaignRead = {
  id: string;
  name: string;
  template: CampaignTemplate;
  description: string; // Plain text. Never show it as HTML
  jobs: CampaignJobDetail[]; // In order, also inactive ones
  openings: number; // All active jobs together
  opens_on: string | null; // YYYY-MM-DD
  closes_on: string | null; // YYYY-MM-DD
  registration_enabled: boolean; // False: the public link takes nobody new
  status: CampaignStatus;
  created_at: string; // ISO time
  rules_in_words: string[]; // Who can apply, one line for each rule. Empty when nothing matters
  setup: CampaignSetup | null; // Null for people without `campaigns.update`
};

type CampaignRuleRead = {
  degrees?: string[];
  year_from?: number | null;
  year_to?: number | null;
  min_marks?: number | null;
  min_experience?: number | null;
  locations?: string[];
};

type CampaignSetup = {
  setup_step: number; // Setup screen to reopen, 0 to 4
  first_step_access: FirstStepAccess; // `open`: start at once. `approval`: wait for a person
  jobs: JobSetup[]; // In the order of `jobs`
  rules: CampaignRuleRead; // Who can apply, the same for every job
  rules_approval: ApprovalRead | null; // Null while who can apply still needs approval
  monitoring: Monitoring | null; // The choice for every step. Null when there is no step
  reviewers: PersonRead[]; // Teammates who rate candidates
  public_slug: string | null; // Null until published
  public_url: string | null; // Apply page to share. Null until then
  copied_from_id: string | null;
  published_at: string | null; // ISO time
  closed_at: string | null; // ISO time
  has_applications: boolean; // Someone applied: a published campaign keeps its name
  updated_at: string; // ISO time. Send it back, unchanged, with the next save
};

type CampaignSort = 'newest' | 'end_date';

type CampaignStatus = 'draft' | 'published' | 'paused' | 'closed';

type CampaignStepNotice = {
  step_id: string;
  kind: StepKind;
  notice: Notice;
};

type CampaignTemplate = 'campus' | 'lateral' | 'sales' | 'blank';

type CampaignTemplateRead = {
  code: CampaignTemplate; // Send it to `POST /campaigns`
  title: string;
  notes: string;
  steps: TemplateStep[];
};

type CampaignUpdate = {
  updated_at: string; // ISO time. `setup.updated_at` exactly as received, without shortening it. 409 when someone else saved in the meantime
  name?: string | null; // max length 120
  description?: string | null; // max length 20000. About the campaign, for the apply page
  jobs?: CampaignJobInput[] | null; // max items 20. Replaces the whole list, in this order. A job that is left out leaves the campaign with its setup, which is refused when someone applied for it here. A new job has no skills and rounds yet. After publishing, add it as `inactive`, prepare and finalise it, and then make it `active`
  registration_enabled?: boolean | null;
  opens_on?: string | null; // YYYY-MM-DD. Null only in a draft
  closes_on?: string | null; // YYYY-MM-DD. Null only in a draft
  setup_step?: number | null; // min 0, max 4. Can be saved in every status
  first_step_access?: FirstStepAccess | null;
};

type CampaignVersion = {
  campaign_updated_at: string; // ISO time. The campaign's new `updated_at`. Send this one with the next change of the setup
};

type CandidateCreate = {
  resume_reading_id?: string | null; // From `POST /resume-readings`. Saves that file as the resume
  linkedin_url?: string;
  portfolio_url?: string;
  name: string;
  email: string;
  phone?: string;
  city?: string;
  experience_band: ExperienceBand;
  current_role?: string;
  current_company?: string;
  notice_period?: NoticePeriod | null; // `Can start in`
  found_via?: FoundVia | null; // `How they found you`
  skills: SkillItem[]; // min items 1, max items 40
  team_note?: string; // Private to the team
  consent: boolean; // Must be true: the person agreed to share their details
  job_id: string; // An active job, from `GET /jobs`
};

type CandidateFields = {
  resume_reading_id?: string | null; // From `POST /resume-readings`. Saves that file as the resume
  linkedin_url?: string;
  portfolio_url?: string;
  name: string;
  email: string;
  phone?: string;
  city?: string;
  experience_band: ExperienceBand;
  current_role?: string;
  current_company?: string;
  notice_period?: NoticePeriod | null; // `Can start in`
  found_via?: FoundVia | null; // `How they found you`
  skills: SkillItem[]; // min items 1, max items 40
  team_note?: string; // Private to the team
  consent: boolean; // Must be true: the person agreed to share their details
};

type CandidateListItem = {
  application_id: string;
  candidate_id: string;
  name: string;
  email: string;
  type: CandidateType; // `NORMAL`: added without a campaign. `CAMPAIGN`: through one
  source: CandidateSource;
  job: PersonRef; // The job: `id` and its title as `name`
  campaign: PersonRef | null;
  has_interview: boolean; // `NORMAL`: true after `POST /candidates/{application_id}/interview`. The candidate then works like one of a campaign
  stage: Stage;
  on_hold: boolean;
  is_closed: boolean; // Selected, rejected or withdrawn
  match_score: number | null; // 0 to 100, when the resume is read
  created_at: string; // ISO time
};

type CandidatePage = {
  organisation_name: string;
  job_name: string;
  campaign_name: string;
  first_name: string;
  must_accept_data_notice: boolean; // Show the data notice first. No step can start before it is accepted
  data_notice: Notice | null; // Only when it must be accepted
  next_step: NextStep;
  progress: ProgressStep[];
  help_request: OwnHelpRequest | null; // The latest request that still waits for an answer
  deletion_requested: boolean;
};

type CandidateQuestion = {
  id: string;
  type: QuestionType;
  body: string; // Plain text
  marks: number; // Weight inside the test
  options: string[]; // Only for `choice`, otherwise empty. In this person's own order
  starter: Record<string, string>; // Only for `code`: the first code for each language
  sample_tests: SampleTest[]; // Only for `code`
};

type CandidateQuestionRead = {
  id: string;
  asked_by: string; // Name of the interviewer
  text: string;
  is_answered: boolean;
};

type CandidateRead = {
  application_id: string;
  candidate_id: string;
  name: string;
  email: string;
  type: CandidateType; // `NORMAL`: added without a campaign. `CAMPAIGN`: through one
  source: CandidateSource;
  job: PersonRef; // The job: `id` and its title as `name`
  campaign: PersonRef | null;
  has_interview: boolean; // `NORMAL`: true after `POST /candidates/{application_id}/interview`. The candidate then works like one of a campaign
  stage: Stage;
  on_hold: boolean;
  is_closed: boolean; // Selected, rejected or withdrawn
  match_score: number | null; // 0 to 100, when the resume is read
  created_at: string; // ISO time
  phone: string;
  city: string;
  experience_years: number | null;
  experience_band: ExperienceBand | null;
  current_role: string;
  current_company: string;
  notice_period: NoticePeriod | null;
  found_via: FoundVia | null;
  linkedin_url: string;
  portfolio_url: string;
  skills: SkillItem[];
  team_note: string; // Private. Never show it to the candidate
  consent_confirmed_at: string | null; // ISO time
  has_resume: boolean; // Open it with `GET /applications/{id}/resume/link`; the match with evidence is `GET /applications/{id}/resume`
  match_status: MatchStatus | null;
  added_by: PersonRef | null;
  can_change_job: boolean; // Only for `NORMAL`, before any test or interview
};

type CandidateSource = 'HR_MANUAL' | 'PUBLIC_LINK' | 'CSV_IMPORT' | 'REFERRAL' | 'LINKEDIN' | 'JOB_PORTAL' | 'ATS_IMPORT' | 'OTHER';

type CandidateType = 'NORMAL' | 'CAMPAIGN';

type CandidateUpdate = {
  job_id?: string | null; // Only before any test or interview
  name?: string | null;
  email?: string | null; // A new email means the invite must be sent again
  phone?: string | null;
  city?: string | null;
  experience_band?: ExperienceBand | null;
  current_role?: string | null;
  current_company?: string | null;
  notice_period?: NoticePeriod | null; // `null` clears it
  found_via?: FoundVia | null; // `null` clears it
  linkedin_url?: string | null;
  portfolio_url?: string | null;
  skills?: SkillItem[] | null; // min items 1, max items 40
  team_note?: string | null;
};

type ChatRead = {
  id: string;
  sender: 'candidate' | 'agent';
  name: string; // Empty for the candidate
  text: string; // Plain text. Never show it as HTML
  is_code: boolean;
  question_id: string | null;
  sent_at: string; // ISO time
};

type ChoiceAnswer = {
  option: number | null; // min 0. Index in the `options` this person got, from 0. `null` clears the answer
};

type CodeAnswer = {
  language: CodeLanguage;
  code: string; // max length 50000
};

type CodeContent = {
  starter: Record<string, string>; // Code the candidate starts from, for each allowed language
  sample_tests: CodeTest[]; // min items 1, max items 5. Shown to the candidate
  hidden_tests: CodeTest[]; // min items 1, max items 20. Used for marking. Never shown to the candidate
};

type CodeLanguage = 'python' | 'javascript' | 'java' | 'cpp';

type CodeResult = {
  passed: number;
  total: number;
  compile_error: string;
  note: string; // AI about the quality of the code. It never changes the mark
  tests: HiddenTestResult[];
};

type CodeTest = {
  input: string; // max length 5000. Given to the program on standard input
  output: string; // max length 5000. What the program must print
};

type ComparedCandidate = {
  application: ApplicationItem;
  experience_years: number | null;
  location: string;
  skills: SkillFinding[]; // Same order as `skills` of the answer, with the best quote
  recommendation: RecommendationRead | null;
  ratings: TeamRating[]; // Only skills that someone rated
};

type ComparedSkill = {
  skill_id: string;
  name: string;
  weight: number;
};

type ComparedStep = {
  step_id: string;
  kind: StepKind;
  name: string;
  weight: number; // Share of the overall score in percent
  pass_mark: number;
};

type Comparison = {
  job: JobBrief;
  steps: ComparedStep[];
  skills: ComparedSkill[];
  candidates: ComparedCandidate[]; // In the order you asked
};

type Confidence = 'low' | 'medium' | 'high';

type ConsentCreate = {
  version: number;
  accepted: true;
  monitoring_version?: number | null; // `consent.monitoring_notice.version`, when it is set
};

type ConsentRead = {
  is_needed: boolean;
  version: number;
  notice: Notice;
  data_notice: Notice | null; // Only when not accepted before
  monitoring_notice: Notice | null; // Only when not accepted yet
};

type ContactRead = {
  state: AttemptState;
  server_now: string; // ISO time
  deadline_at: string; // ISO time. Moves when an interview continues after a lost connection
};

type Criterion = {
  skill_id: string; // A skill of this job
  text: string; // min length 1, max length 500. What to look for
  marks: number; // min 1, max 100
  by_tests?: boolean; // NEW. default false. Only for a project: the hidden tests give the mark of this line. AI suggests the others
};

type CriterionRead = {
  criterion: number; // From 0
  skill_id: string;
  text: string;
  marks: number; // Weight. All lines together make 100
  mark: MarkRead | null; // Null when hidden or not finished
};

type Dashboard = {
  has_campaigns: boolean; // False: show `Create your first job` and not a page of zeros
  open_jobs: number; // Different jobs in published campaigns
  open_campaigns: number; // Published campaigns
  draft_campaigns: number;
  candidates: number; // Applications. Someone who applied for two jobs counts twice
  on_hold: number; // On hold and not decided yet
  stages: StageCounts; // Where people are now
  recent_interviews: RecentInterview[]; // The newest 5. Empty for people who cannot see candidates
  actions: HomeActions; // What needs this person now: the first 5, and the total. `GET /home/actions` has more. Filters do not change it
  credits_left: number | null; // Interview credits. Null for people who cannot see all candidates
};

type DecisionOutcome = 'move_forward' | 'hold' | 'end_hold' | 'select' | 'reject';

type DecisionRead = {
  id: string;
  outcome: DecisionOutcome;
  reason: string; // Never shown to the candidate
  from_stage: Stage;
  to_stage: Stage;
  step_id: string | null; // NEW. move_forward: the round it opened
  unchecked_warnings: number; // Open warnings at that moment
  decided_by: string | null; // Name
  created_at: string; // ISO time
};

type DecisionRequest = {
  outcome: DecisionOutcome;
  reason?: string; // max length 2000. At least 5 characters, except for `end_hold`. The candidate never sees it
  version: number; // min 1. The application's `version` that you loaded
  confirm?: boolean; // default false. Needed to select or reject while warnings are not checked or the score is not complete: "I understand and want to decide now"
  window?: WindowInput | null; // Required only when the next step is the interview, else ignored
  message?: string | null; // max length 5000. Your text instead of the standard message to the candidate. Ignored for `hold` and `end_hold`, which send nothing
};

type DecisionResult = {
  decision_id: string;
  application_id: string;
  outcome: DecisionOutcome;
  from_stage: Stage;
  stage: Stage; // The stage now
  on_hold: boolean;
  version: number; // Send this with the next decision
  unchecked_warnings: number; // Warnings nobody had checked at that moment
  message_queued: boolean; // Whether an email goes to the candidate
};

type DeletionRequested = {
  status: DeletionStatus;
};

type DeletionRequestRead = {
  id: string;
  application_id: string;
  campaign_id: string;
  campaign_name: string;
  job_title: string;
  name: string | null; // Null when the data was deleted
  email: string | null; // Null when the data was deleted
  status: DeletionStatus;
  created_at: string; // ISO time
  done_at: string | null; // ISO time
};

type DeletionResult = {
  id: string;
  application_id: string;
  status: DeletionStatus;
  resume_deleted: boolean | null; // `false`: file storage did not answer. Send the same request again to remove the file. Null when there was no resume
};

type DeletionStatus = 'asked' | 'done';

type Difficulty = 'easy' | 'medium' | 'hard';

type DirectCandidateBulkItemResult = {
  index: number; // Position in `items`, from 0
  added: boolean;
  application_id: string | null;
  problem: string; // Ready to show. Empty when added
};

type DiscussionContent = {
  kind: 'group_discussion';
  topic: string; // min length 1, max length 500. The question to discuss. Own words, or from `GET /discussion-topics`
  background: string; // min length 1, max length 5000. What everyone reads before it starts
  min_people?: number; // default 4. min 3, max 12. Smallest group
  max_people?: number; // default 8. min 3, max 12. Largest group
  criteria: Criterion[]; // max items 10. Each person gets their own marks
};

type EmploymentType = 'full_time' | 'part_time' | 'contract' | 'internship';

type EvaluationRead = {
  summary: string;
  questions: QuestionAssessment[];
  skills: SkillAssessment[];
  limitations: string[];
  hints_used: number;
  unanswered: number;
  updated_at: string; // ISO time
};

type EvaluationResult = {
  status: EvaluationStatus;
  evaluation: EvaluationRead | null; // Only when `status` is `ready`. A person makes the decision
  marks_hidden?: boolean; // default false. True until an interviewer has rated the candidate
};

type EvaluationStatus = 'none' | 'processing' | 'ready' | 'failed';

type EventList = {
  items: EventRead[];
};

type EventRead = {
  id: string;
  type: string;
  category: string;
  detail: string;
  turn_id: string | null;
  happened_at: string; // ISO time
  confidence: number | null; // 0 to 100, only for automatic analysis
  review: ReviewResult | null;
  review_note: string | null;
  reviewed_at: string | null; // ISO time
};

type EventReview = {
  review: ReviewResult;
  note?: string; // max length 2000
};

type ExperienceBand = 'under_1' | '1_to_2' | '2_to_4' | '5_plus';

type ExplanationCreate = {
  warning_id: string;
  text: string; // max length 300. Empty text counts as skipped
};

type ExplanationsCreate = {
  items: ExplanationCreate[]; // max items 500. Send an empty list to skip the explanations
};

type FileKind = 'job_description' | 'resume' | 'submission' | 'task_file';

type FileLink = {
  url: string; // Downloads the file. Do not save it: it stops working
  expires_at: string; // ISO time
};

type FileRead = {
  id: string;
  kind: FileKind;
  filename: string;
  mime_type: string;
  size: number; // Size in bytes
  created_at: string; // ISO time
};

type FileType = 'pdf' | 'image' | 'document' | 'sheet';

type FirstStepAccess = 'open' | 'approval';

type FormField = 'degree' | 'graduation_year' | 'marks_percent' | 'experience_years' | 'location';

type FoundVia = 'job_site' | 'referral' | 'campus' | 'company_website' | 'agency';

type FromSavedRequest = {
  ids: string[]; // min items 1, max items 50. Saved questions, in the order to add them
  skill_id?: string | null; // Used for questions whose skill name this job does not have
  step_id?: string | null; // The round it belongs to. It can be left out when the job has one round of this kind
};

type Funnel = {
  applied: number;
  invited: number; // Reached a test or interview
  started: number; // Started at least one step
  completed: number; // Finished every step they had to do
  selected: number; // Selected by the team
};

type HelpAction = 'approve' | 'talk' | 'arrange';

type HelpReply = {
  action: HelpAction; // `approve` switches on extra time, text only or no camera, depending on the request. `talk` only sends the reply and can be followed by another action. `arrange` leaves out the AI interview
  reply?: string; // max length 2000. Sent to the candidate. Required for `talk`, otherwise a standard text is used when it is empty
  meeting_url?: string; // max length 500. Required for `arrange`. An https address
};

type HelpRequestCreate = {
  type: HelpType;
  note?: string; // max length 2000. In the candidate's own words
};

type HelpRequestRead = {
  id: string;
  application_id: string;
  type: HelpType;
  note: string;
  status: HelpStatus;
  reply: string;
  meeting_url: string | null;
  created_at: string; // ISO time
};

type HelpStatus = 'waiting' | 'approved' | 'talking' | 'arranged';

type HelpType = 'extra_time' | 'text_only' | 'fewer_checks' | 'human_interview' | 'no_agreement' | 'other';

type HiddenTestResult = {
  number: number; // From 1
  input: string;
  expected: string;
  output: string;
  error: string;
  status: TestStatus;
};

type HistoryItem = {
  id: string;
  action: string; // Code, such as `application.answers_opened`
  label: string; // Ready to show, such as `Answers opened`
  actor: string; // Name at the time, or `system` / `candidate`
  created_at: string; // ISO time
  before: Record<string, unknown> | null; // Old values, when saved
  after: Record<string, unknown> | null; // New values, when saved
};

type HomeAction = {
  application_id: string;
  campaign_id: string;
  campaign_name: string;
  job_title: string;
  name: string;
  stage: Stage;
  on_hold: boolean;
  applied_at: string; // ISO time
  next_action: NextAction;
};

type HomeActions = {
  items: HomeAction[]; // At most 50, the most urgent kind first, then the oldest
  total: number; // Everyone who needs this person
};

type ImportCheck = {
  rows: ImportRowRead[];
  ready: number;
  with_problems: number;
};

type ImportRequest = {
  rows: ImportRow[]; // min items 1, max items 1000
};

type ImportResult = {
  added: number;
  skipped: number;
  skipped_rows: ImportRowRead[];
};

type ImportRow = {
  name?: string; // max length 2000. Required
  email?: string; // max length 2000. Required
  job?: string; // max length 2000. Required: the job title
  phone?: string; // max length 2000
  city?: string; // max length 2000
  experience?: string; // max length 2000. Years such as `3`, or a band such as `2 to 4 years`
  current_role?: string; // max length 2000
  current_company?: string; // max length 2000
  can_start_in?: string; // max length 2000. `Right away`, or `15`, `30`, `60` or `90` days
  skills?: string; // max length 2000. Separated by commas
};

type ImportRowRead = {
  row: number; // Position in the list, from 1
  name: string;
  email: string;
  job: string;
  job_id: string | null; // The job found for the title
  ready: boolean;
  problems: string[]; // Ready to show, such as `Needs name` or `Job not found`
};

type InterviewerIntro = {
  name: string;
  role: InterviewerRole;
};

type InterviewerRole = 'hr' | 'domain' | 'manager' | 'technical' | 'culture';

type InterviewerVoice = 'priya' | 'rohan' | 'florence';

type InterviewFromTemplate = {
  template_id: ReadyMadeCode | string; // `id` of a saved template, or `campus`, `lateral` or `sales`. Only its AI interview is used
};

type InterviewInfo = {
  state: InvitationState;
  first_name: string;
  company: string;
  job_title: string;
  minutes: number;
  starts_at: string; // ISO time
  ends_at: string; // ISO time
  waiting_room_at: string; // ISO time. When the waiting room opens
  time_zone: string;
  server_now: string; // ISO time
  recording_mode: VoiceInterviewRecordingMode; // What will really be recorded
  interviewers: InterviewerIntro[];
  consent: ConsentRead;
  next_steps: string;
};

type InterviewProgress = {
  now: number; // Number of the current main question, from 1. A follow-up keeps the number of its question
  about: number; // How many main questions are planned. Fewer are asked when the time is up
};

type InterviewQuestionChanged = {
  campaign_updated_at: string; // ISO time. The campaign's new `updated_at`. Send this one with the next change of the setup
  question: InterviewQuestionRead;
};

type InterviewQuestionCreate = {
  step_id?: string | null; // The round it belongs to. It can be left out when the job has one round of this kind
  skill_id: string; // A skill of one of the jobs. The question belongs to that job
  asked_by: InterviewerRole;
  body: string; // min length 1, max length 5000
  follow_up?: string; // default "Can you give one example?". min length 1, max length 1000. Asked at most once after the answer
  expected_points?: string[]; // max items 10. What a good answer covers
  difficulty?: Difficulty; // default "medium"
  answer_seconds?: number | null; // min 30, max 300. Voice call: after this time no follow-up is asked. Nobody is cut off. Null: standard
};

type InterviewQuestionRead = {
  id: string;
  step_id: string | null; // The round it belongs to
  skill_id: string;
  asked_by: InterviewerRole;
  body: string;
  follow_up: string;
  expected_points: string[];
  difficulty: Difficulty;
  answer_seconds: number | null; // Voice call: after this time no follow-up is asked. Nobody is cut off. Null: standard
  source: QuestionSource;
  position: number;
};

type InterviewQuestionUpdate = {
  skill_id?: string | null;
  asked_by?: InterviewerRole | null;
  body?: string | null; // min length 1, max length 5000
  follow_up?: string | null; // min length 1, max length 1000
  expected_points?: string[] | null; // max items 10
  difficulty?: Difficulty | null;
  answer_seconds?: number | null; // min 30, max 300. Voice call: after this time no follow-up is asked. Nobody is cut off. Null: standard
};

type InterviewRead = {
  state: AttemptState; // `needs_team`: the connection was lost for more than 10 minutes and the company decides what happens
  mode: AttemptMode; // Never affects the score
  server_now: string; // ISO time. Use it with `deadline_at` to show the clock, because the computer's clock can be wrong
  deadline_at: string; // ISO time. After this time the current question can still be answered, and no new one is asked
  turns: InterviewTurnRead[]; // Every question asked so far, in order, with the current one
  current: TurnQuestion | null; // The question to answer now. Null when the interview is over
  progress: InterviewProgress;
};

type InterviewSetup = {
  interviewers: SectionLead[]; // min items 1, max items 5. 1 to 5, in the order they speak
  resume_percent: number; // min 0, max 50. Share of questions about the candidate's own resume. The rest are the must-ask questions, the same for everyone
};

type InterviewSetupUpdate = {
  interviewers: SectionLead[]; // min items 1, max items 5. 1 to 5, in the order they speak
  resume_percent: number; // min 0, max 50. Share of questions about the candidate's own resume. The rest are the must-ask questions, the same for everyone
  updated_at: string; // ISO time. `campaign_updated_at` exactly as received. 409 when someone else saved in the meantime
};

type InterviewTurnRead = {
  id: string;
  asked_by: InterviewerRole; // Which interviewer is speaking
  kind: TurnKind; // `own_answer` is about the candidate's own test answer. Everyone who has one gets it
  body: string; // The question. Show it as text, never as HTML
  answer: string; // Empty when skipped or not answered yet
  answered: boolean; // True also when the question was skipped
};

type InterviewWindowRead = {
  starts_at: string; // ISO time
  ends_at: string; // ISO time
  time_zone: string; // IANA timezone shown to the candidate
  state: WindowState; // Compared with the server's clock
  new_time_request: string | null; // The candidate's words when they asked for another time and nobody has answered. Offering a time clears it
};

type InvitationCreate = {
  starts_at?: string | null; // ISO time. Only without a campaign. In a campaign the interview time is used
  ends_at?: string | null; // ISO time
  time_zone?: string; // default "Asia/Kolkata"
  minutes?: number | null; // min 5, max 90. Only without a campaign; 30 when left out
  recording_mode?: RecordingMode; // default "audio"
  questions?: InvitationQuestion[]; // max items 10. Extra questions for this person. They are always asked
};

type InvitationCreated = {
  invitation: InvitationRead;
  url: string; // Shown only now. It cannot be read again
  code: string; // Shown only now. 6 letters and digits
};

type InvitationOpen = {
  token?: string | null; // max length 200
  code?: string | null; // max length 20
};

type InvitationQuestion = {
  text: string; // min length 1, max length 1000
  skill?: string; // max length 120. Name of a skill of the job. Empty means Communication
  asked_by?: InterviewerRole; // default "domain"
  is_practical?: boolean; // default false. Answered in the chat or on a shared screen
};

type InvitationRead = {
  id: string;
  state: InvitationState;
  starts_at: string; // ISO time
  ends_at: string; // ISO time
  time_zone: string;
  minutes: number;
  recording_mode: VoiceInterviewRecordingMode;
  questions: InvitationQuestion[];
  consented_at: string | null; // ISO time
  is_no_show: boolean; // The time passed and nobody joined
};

type InvitationResult = {
  invitation: InvitationRead | null;
};

type InvitationState = 'upcoming' | 'open' | 'running' | 'stopped' | 'finished';

type JobAdded = {
  job_id: string; // The new job. Open its setup
  campaign: CampaignRead;
};

type JobBrief = {
  job_id: string;
  title: string; // Can be empty while a draft
};

type JobCount = {
  job_id: string;
  title: string; // Can be empty while a draft
  applied: number; // People who applied for this job here
};

type JobCreate = {
  title: string; // min length 2, max length 255
  description?: string; // max length 20000
  industry?: string; // max length 200. AI uses the organisation's industry when it is empty
  requirements?: string[]; // max items 20. What a person must have. AI makes these must-have skills
  department?: string; // max length 100
  employment_type?: EmploymentType | null;
  experience_min?: number | string | null; // min 0, max 60
  experience_max?: number | string | null; // min 0, max 60
  openings?: number; // default 1. min 1, max 100000
  status?: JobStatus; // default "active". `draft` or `active`. Only an active job takes new people
  skills?: JobSkillInput[]; // max items 40. In the order to show them. Used for people added without a campaign; a campaign keeps its own skills for each of its jobs
};

type JobDuplicate = {
  updated_at: string; // ISO time. `setup.updated_at` exactly as received, without shortening it. 409 when someone else saved in the meantime
};

type JobFromTemplate = {
  template_id: ReadyMadeCode | string; // `id` of a saved template, or `campus`, `lateral` or `sales`
  title?: string | null; // min length 1, max length 255. Leave it out to use the title it has
  updated_at: string; // ISO time. `setup.updated_at` exactly as received, without shortening it. 409 when someone else saved in the meantime
};

type JobListItem = {
  id: string;
  title: string;
  department: string;
  employment_type: EmploymentType | null;
  experience_min: number | null; // Years
  experience_max: number | null; // Years
  openings: number;
  status: JobStatus;
  skill_count: number; // Skills of the job itself
  active_applications: number; // People in progress for this job, from campaigns and added directly
  created_at: string; // ISO time
};

type JobQueued = {
  job_id: string;
  status: BackgroundJobJobStatus;
};

type JobRead = {
  id: string;
  title: string;
  department: string;
  employment_type: EmploymentType | null;
  experience_min: number | null; // Years
  experience_max: number | null; // Years
  openings: number;
  status: JobStatus;
  skill_count: number; // Skills of the job itself
  active_applications: number; // People in progress for this job, from campaigns and added directly
  created_at: string; // ISO time
  description: string; // Plain text. Never show it as HTML
  industry: string; // Can be empty
  requirements: string[]; // What a person must have
  skills: JobSkillRead[];
  campaign_count: number; // Campaigns that hire for this job
  can_edit_details: boolean; // False when a campaign uses the job: its details then change in that campaign. Status, openings and skills can always change
};

type JobRounds = {
  job_id: string;
  rounds: RoundRead[]; // In order
  skills_approved: boolean;
  rounds_approved: boolean; // The plan, not the content
  plan_problems: string[]; // What the plan needs for approval
  plan_has_edits: boolean; // A person changed a round or its content. Ask before a new plan
  plan_job: BackgroundJobJobRead | null; // The latest request for rounds, or null
  missing: MissingItem[]; // What blocks finalising the job
  publish_problems: string[]; // Why the rounds cannot run on Verviq yet. They do not block finalising
  finalised_at: string | null; // ISO time
  is_locked: boolean; // Someone applied or was invited: everything is read only
  campaign_updated_at: string; // ISO time. Send it back, unchanged, as `updated_at` with the next save
};

type JobSetup = {
  job_id: string;
  skills: SkillRead[];
  approvals: ApprovalRead[]; // `skills` and `steps` of this job, only when approved
  is_locked: boolean; // Someone applied or was invited: the job details, skills, rounds, interviewers and questions are read only. Duplicate the job to change them
  suggestions_simulated: boolean; // The last suggestions came from a prepared template, not from AI
  suggestion_job: BackgroundJobJobRead | null; // The latest request for skills for this job, or null
  finalised_at: string | null; // ISO time. A person confirmed the whole setup. It is read only until reopened
  source_template_id: string | null; // The template it was made from, saved or ready-made, or null
};

type JobSkillInput = {
  name: string; // min length 1, max length 120
  need?: SkillNeed; // default "required". A required skill counts twice in the resume match
};

type JobSkillRead = {
  id: string;
  name: string;
  need: SkillNeed;
};

type JobsQueued = {
  items: JobQueued[];
};

type JobStatus = 'draft' | 'active' | 'closed';

type JobUpdate = {
  title?: string | null; // min length 2, max length 255
  description?: string | null; // max length 20000
  industry?: string | null; // max length 200
  requirements?: string[] | null; // max items 20
  department?: string | null; // max length 100
  employment_type?: EmploymentType | null; // `null` clears it
  experience_min?: number | string | null; // min 0, max 60. `null` clears it
  experience_max?: number | string | null; // min 0, max 60. `null` clears it
  openings?: number | null; // min 1, max 100000
  status?: JobStatus | null; // `closed`: nobody new can be added to the job
  skills?: JobSkillInput[] | null; // max items 40
};

type JoinDetails = {
  session_id: string;
  url: string; // LiveKit address
  token: string; // Valid for a short time and only for this room
  is_new: boolean; // False when the candidate joins again
};

type KitList = {
  items: KitRead[];
  can_run: boolean; // False while projects cannot run here. Do not offer them then
};

type KitRead = {
  kit: ProjectKit;
  name: string;
  includes: string; // What is installed
  rules: string; // Which files it expects
};

type LeaveOutRequest = {
  step_id: string;
  reason: string; // min length 5, max length 2000
};

type LeaveOutResult = {
  application_id: string;
  step_id: string;
};

type Level = 'easy' | 'medium' | 'hard';

type LinkRequest = {
  slug: string; // min length 1, max length 64. From the apply page
  email: string; // max length 200
};

type ListSort = 'newest' | 'name';

type MarkChangeRequest = {
  score: number; // min 0, max 100
  reason: string; // min length 5, max length 2000. Replaces the earlier reason
};

type MarkChangeResult = {
  id: string;
  application_id: string;
  attempt_id: string;
  score: number;
  marked_by: MarkedBy;
  reason: string;
  first_score: number | null; // The value before the first change; null when there was none
  first_marked_by: MarkedBy | null;
  changed_by_id: string;
  changed_by_name: string;
  changed_at: string; // ISO time
};

type MarkedBy = 'key' | 'tests' | 'ai' | 'person';

type MarkRead = {
  id: string;
  score: number | null; // Null: a person must mark this answer
  marked_by: MarkedBy;
  is_ai_suggestion: boolean;
  reason: string;
  quote: string; // Exact words from the answer
  covered_points: string[] | null; // Expected points the answer covers, from AI. Null when not checked
  missed_points: string[] | null; // Expected points that are missing, from AI. Null when not checked
  first_score: number | null; // Value before a person changed it
  first_marked_by: MarkedBy | null;
  changed_by: string | null; // Name
  changed_at: string | null; // ISO time
};

type MatchResult = 'matched' | 'unclear' | 'missing';

type MatchStatus = 'waiting' | 'ready' | 'unreadable' | 'failed';

type MessagePreview = {
  subject: string;
  body: string; // Can be edited and sent back. Keep `[personal link]`; if it is removed from a message that needs the link, the link is added at the end
};

type MessagePreviewRequest = {
  template: MessageTemplate;
  starts_at?: string | null; // ISO time. Interview time, for `interview_invite` and `new_time`
  ends_at?: string | null; // ISO time. End of that time
  time_zone?: string | null; // min length 1, max length 64. Timezone the candidate reads the times in
};

type MessageRead = {
  id: string;
  application_id: string;
  campaign_id: string;
  candidate_name: string;
  template: MessageTemplate;
  to_email: string; // Empty after the person's data was deleted
  subject: string;
  body: string; // Plain text. `[personal link]` stands where the email had the link
  status: MessageStatus; // `queued` waits for the worker. `simulated` means that email is not set up, so nothing was sent. All except `sent` can be sent again
  created_at: string; // ISO time
  sent_at: string | null; // ISO time. When the email service accepted it
};

type MessageStatus = 'queued' | 'sent' | 'failed' | 'simulated';

type MessageTemplate = 'application_received' | 'added_by_company' | 'new_link' | 'test_open' | 'interview_invite' | 'work_task_open' | 'discussion_next' | 'new_time' | 'second_try' | 'help_reply' | 'campaign_open_again' | 'selected' | 'not_selected' | 'data_deleted';

type MissingItem = {
  step: SetupStep; // Setup screen that fixes it
  job_id: string | null; // The job it is about, or null
  text: string;
};

type MissingItems = {
  missing: MissingItem[]; // Empty when it can be published
};

type ModeUpdate = {
  mode: AttemptMode;
};

type Monitoring = 'screen' | 'screen_camera';

type MonitoringUpdate = {
  monitoring: Monitoring;
};

type NewTimeRequest = {
  text: string; // min length 1, max length 2000. Which times suit the candidate
};

type NextAction = {
  code: ActionCode;
  text: string; // Ready to show, such as `Check 2 warnings`
  who: ActionOwner; // Who has to act
};

type NextStep = {
  code: NextStepCode;
  heading: string; // Ready to show
  text: string; // Ready to show under the heading
  button: string | null; // Label of the main button, or null for none
  step_id: string | null; // The step the button opens
  attempt_id: string | null; // The started attempt to continue
  opens_at: string | null; // ISO time. Start of the interview time
  closes_at: string | null; // ISO time. End of the interview time
  time_zone: string | null; // Show the interview time in this timezone
  meeting_url: string | null; // With `human_interview`: what the button opens
  can_ask_for_time: boolean; // Show `Ask for another time`, for `POST /candidate/interview-window/request`
  time_requested: boolean; // Another time was asked for and the company has not answered
};

type NextStepCode = 'application_received' | 'test_open' | 'test_in_progress' | 'interview_not_open' | 'interview_open' | 'interview_in_progress' | 'interview_time_passed' | 'interview_stopped' | 'work_task_open' | 'work_task_in_progress' | 'discussion_next' | 'discussion_in_progress' | 'campaign_paused' | 'campaign_closed' | 'human_interview' | 'nothing_to_do' | 'selected' | 'rejected';

type NotAskedQuestion = {
  question_id: string;
  skill_id: string;
  asked_by: InterviewerRole;
  body: string;
};

type NoteRead = {
  id: string;
  body: string;
  author_id: string;
  author: string | null; // Name
  created_at: string; // ISO time
};

type NoteRequest = {
  body: string; // min length 1, max length 5000
};

type NoteResult = {
  id: string;
  application_id: string;
  author_id: string;
  author_name: string;
  body: string;
  created_at: string; // ISO time
};

type Notice = {
  title: string;
  version: number; // A candidate accepts a version. A higher one must be accepted again
  sections: NoticeSection[];
};

type NoticeAccept = {
  version: number; // min 1. The `version` of the notice that was read
};

type NoticePeriod = 'now' | '15_days' | '30_days' | '60_days' | '90_days';

type NoticeSection = {
  heading: string;
  items: string[];
};

type OrderRequest = {
  ids: string[]; // min items 1, max items 50. Every test question of one round, drafts too, in the new order
};

type OwnHelpRequest = {
  id: string;
  type: HelpType;
  note: string;
  status: HelpStatus;
  created_at: string; // ISO time
};

type OwnWarning = {
  id: string;
  type: WarningType;
  happened_at: string; // ISO time
  seconds: number | null;
  characters: number | null;
  place: string;
  explanation: string | null;
};

type OwnWarnings = {
  items: OwnWarning[]; // In order of time, at most 500
  warnings_explained: boolean; // True after the explanations were sent or skipped
};

type PersonalLink = {
  url: string; // Opens this person's page. It is shown once and cannot be read again. Share it only with this person
  expires_at: string; // ISO time
};

type PersonRatings = {
  user_id: string;
  name: string | null; // Null when the person left the platform
  rated_at: string; // ISO time
  ratings: SkillRating[];
};

type PersonRead = {
  id: string; // User ID
  name: string;
};

type PersonRef = {
  id: string;
  name: string;
};

type PlaybackLink = {
  url: string; // Private link that stops working after a few minutes
  expires_at: string; // ISO time
  mime_type: string;
};

type PreviewKind = 'pdf' | 'text' | 'none';

type ProcessingStatus = 'waiting' | 'ready' | 'original' | 'failed' | 'deleted';

type ProgressState = 'waiting' | 'open' | 'in_progress' | 'done';

type ProgressStep = {
  step_id: string;
  kind: StepKind;
  name: string; // NEW. Such as `SQL test`. A kind can come more than once
  minutes: number; // Time limit, with approved extra time
  state: ProgressState; // `waiting` until the candidate can start it
};

type ProjectContent = {
  kit: ProjectKit;
  starter_files: ProjectFile[]; // max items 40. What the candidate starts with, also the tests they may see
  hidden_tests: ProjectFile[]; // max items 10. Added after submitting. Never shown to the candidate
  solution?: ProjectFile[]; // max items 40. One right answer, for the team. Never shown to the candidate
  test_count?: number | null; // Set by the server: how many hidden tests a right solution passed. Null: not checked, or the check failed. What you send is ignored
  check_problems?: string[]; // Set by the server: what the last check found. Empty when it was fine, or when the files changed after it. What you send is ignored
};

type ProjectFile = {
  path: string; // max length 200. From the main folder
  content: string; // max length 50000
};

type ProjectKit = 'frontend' | 'node' | 'python';

type ProjectResult = {
  passed: number;
  total: number;
  tests: TestResult[];
  output: string;
};

type ProjectRunRead = {
  id: string;
  status: RunStatus; // `running`: load again every second. `failed`: offer to try again
  message: string; // Show this
  results: TestResult[]; // Only for tests
  output: string; // What the program printed, when it did not start or the tests did not run
  url: string | null; // Only for a preview: show it in a frame. It ends at `expires_at`
  expires_at: string | null; // ISO time. Start the preview again before this to keep it open
};

type ProjectTask = {
  kit: KitRead;
  starter_files: ProjectFile[]; // Show these while `work.project_files` is empty
  can_run: boolean; // False: hide the buttons for tests and preview
};

type Proof = 'know' | 'explain' | 'make';

type PublicCampaign = {
  state: Availability; // Show the form only when `open`. The others have their own message
  name: string;
  organisation_name: string;
  opens_on: string | null; // YYYY-MM-DD
  closes_on: string | null; // YYYY-MM-DD. The last day people can apply
  time_zone: string; // The dates are days in this timezone
  details: PublicCampaignDetails | null; // Only when `open`
};

type PublicCampaignDetails = {
  description: string; // About the campaign. Can be empty. Plain text, never show it as HTML
  jobs: PublicJob[]; // The jobs people can apply for. With more than one, let the person choose and send its `job_id`
  fields: FormField[]; // Extra form fields to show. Each one is required. Name, email, phone and resume are always shown. The same for every job
};

type PublicJob = {
  job_id: string;
  title: string; // Can be empty while a draft
  description: string; // Plain text. Never show it as HTML
  industry: string; // Can be empty
  requirements: string[]; // What a person must have
  department: string;
  employment_type: EmploymentType | null;
  experience_min: number | null; // Years
  experience_max: number | null; // Years
  openings: number; // People to hire for this job in this campaign
  steps: PublicStep[]; // What happens after applying for this job, in order
  has_interview: boolean; // Show `You will talk to an AI interviewer, not a person`
  data_notice: Notice; // Show the one of the chosen job next to the consent box
};

type PublicStep = {
  kind: StepKind;
  name: string; // NEW. Such as `SQL test`. A kind can come more than once
  minutes: number;
};

type QrCode = {
  svg: string; // An `<svg>` element without a fixed size
};

type QuestionAssessment = {
  turn_id: string;
  level: 'strong' | 'adequate' | 'limited' | 'not_shown';
  evidence: string; // Exact words of the answer
  reason: string;
  missing: string; // What the answer did not show
};

type QuestionRead = {
  id: string;
  position: number;
  parent_id: string | null;
  asked_by: string; // Name of the interviewer
  origin: string;
  skill: string;
  text: string;
  answer: string;
  status: string | null; // asked / answered / unanswered
  asked_at: string; // ISO time
  answered_at: string | null; // ISO time
};

type QuestionSource = 'ai' | 'person' | 'bank';

type QuestionsRead = {
  job_id: string;
  test_questions: TestQuestionRead[]; // In order
  interview_questions: InterviewQuestionRead[];
  locked: boolean; // True when someone has started a step of this job, or the campaign is closed: read only
  campaign_updated_at: string; // ISO time. The campaign's new `updated_at`. Send this one with the next change of the setup
};

type QuestionsStatus = 'off' | 'no_resume' | 'not_started' | 'preparing' | 'ready' | 'failed';

type QuestionType = 'choice' | 'written' | 'case' | 'code';

type RatingsRequest = {
  ratings: SkillRatingInput[]; // min items 1, max items 100. Exactly one for each skill
};

type RatingsResult = {
  application_id: string;
  rated_skills: number;
};

type ReadFields = {
  name: string;
  email: string;
  phone: string;
  city: string;
  experience_years: number | null;
  experience_band: ExperienceBand | null; // From `experience_years`, ready to preselect
  current_role: string;
  current_company: string;
  linkedin_url: string;
  portfolio_url: string;
  skills: string[]; // Show them as `From resume`
};

type ReadingList = {
  items: ReadingRead[]; // In the order asked. IDs that are not found are left out
};

type ReadingPreview = {
  reading_id: string;
  filename: string;
  kind: PreviewKind; // `pdf`: show `url` in an iframe. `text`: a DOCX, show `text`. `none`: nothing can be shown
  url: string | null; // Only for `pdf`. Opens in the browser. Do not save it: it stops working at `expires_at`
  expires_at: string | null; // ISO time
  text: string; // Only for `text`: the text read from the file
};

type ReadingQueued = {
  reading_id: string; // Send it as `resume_reading_id` when saving
  job_id: string; // The background job, for `GET /background-jobs`
  status: BackgroundJobJobStatus;
};

type ReadingRead = {
  reading_id: string;
  filename: string;
  status: ReadingStatus; // `waiting`: poll again. `unreadable`: fill the form by hand; the file can still be saved. `failed`: the AI could not read it, fill by hand
  fields: ReadFields | null; // Only when `ready`
  is_simulated: boolean; // Read without AI, in demo mode
  used: boolean; // Already saved with a candidate
};

type ReadingStatus = 'waiting' | 'ready' | 'unreadable' | 'failed';

type ReadyMadeCode = 'campus' | 'lateral' | 'sales';

type RecentInterview = {
  application_id: string;
  campaign_id: string;
  campaign_name: string;
  job_title: string;
  candidate_name: string;
  state: AttemptState; // `submitted`: finished
  started_at: string; // ISO time
  submitted_at: string | null; // ISO time
};

type RecommendationLabel = 'recommend_advance' | 'review_further' | 'not_recommended';

type RecommendationRead = {
  label: RecommendationLabel;
  label_text: string; // Ready to show, such as `Review further`
  confidence: Confidence;
  summary: string; // Can be empty
  reasons: RecommendationReason[];
  skills_not_covered: SkillRef[]; // No answer for them, so AI knows nothing about them
  note: string; // Always show it next to the label
  is_outdated: boolean; // A mark or a round changed since. Offer to ask again
  is_simulated: boolean; // Made from the scores, without AI
  created_at: string; // ISO time
};

type RecommendationReason = {
  text: string;
  attempt_id: string;
  question_id: string | null; // Test question, or null
  turn_id: string | null; // Interview question, or null
  criterion?: number | null; // NEW. Line of the scoring guide, from 0, or null
};

type RecordingList = {
  items: RecordingRead[];
};

type RecordingMode = 'off' | 'audio' | 'video';

type RecordingRead = {
  id: string;
  part: number; // A new part starts when an earlier one broke off
  mode: 'audio' | 'video';
  status: RecordingStatus;
  processing_status: ProcessingStatus; // `ready` and `original` can be played
  speaker_analysis: SpeakerAnalysisStatus; // `unavailable` means that nobody looked for a second voice
  file_format: string;
  duration_ms: number | null;
  original_size: number | null;
  size: number | null;
  started_at: string | null; // ISO time
  ended_at: string | null; // ISO time
  error_code: string | null;
  expires_at: string | null; // ISO time
};

type RecordingStatus = 'starting' | 'active' | 'ending' | 'complete' | 'failed';

type ReportAttemptRead = {
  id: string;
  step_id: string;
  step_kind: StepKind;
  number: number; // 1 for the first try
  state: AttemptState;
  mode: AttemptMode;
  started_at: string; // ISO time
  deadline_at: string; // ISO time
  submitted_at: string | null; // ISO time
  submitted_by: SubmittedBy | null;
  counted: boolean; // The latest finished try, used for the score
};

type ReportRuleRead = {
  result: RuleResult;
  reasons: Record<string, unknown>[]; // `{rule, result, expected, actual}` for rules not met or unknown
  override_reason: string | null; // Why a person accepted them anyway; null when nobody did
  override_by: string | null; // Name of that person
};

type ReportTurnRead = {
  id: string;
  position: number;
  asked_by: InterviewerRole;
  kind: TurnKind;
  source: AnswerSource; // Where the question came from
  source_text: string; // Ready to show, such as `Resume`
  parent_id: string | null; // follow_up: the question it belongs to
  test_question_id: string | null; // own_answer: the test question it is about
  skill_id: string;
  body: string;
  expected_points: string[];
  answer: string; // Empty when skipped
  asked_at: string; // ISO time
  answered_at: string | null; // ISO time
  mark: MarkRead | null; // Null when hidden or not finished. A follow-up never has one: it is marked together with its question
};

type ReportWindowRead = {
  step_id: string | null; // NEW. The interview round it is for
  starts_at: string; // ISO time
  ends_at: string; // ISO time
  time_zone: string;
  missed: boolean; // The time passed without the interview
};

type RequestKind = 'help_request' | 'session_stopped' | 'new_time_requested' | 'missed_time' | 'deletion_request';

type ResumeFileRead = {
  filename: string;
  status: ResumeFileStatus; // `no_match`: nobody in this campaign has this email. `refused`: the file was not saved
  reason: string; // Ready to show. Empty when saved
  application_id: string | null; // Whose resume it is, when found
};

type ResumeFileStatus = 'saved' | 'no_match' | 'refused';

type ResumeMatchItem = {
  skill_id: string;
  skill_name: string;
  result: MatchResult;
  quote: string; // The exact line of the resume. Empty when `missing`
};

type ResumeQuestionRead = {
  id: string;
  skill_id: string;
  asked_by: InterviewerRole;
  body: string; // Show it as text, never as HTML
  follow_up: string;
  expected_points: string[];
  resume_quote: string; // The resume line it is about
  edited_at: string | null; // ISO time. Null while it is all from AI
  position: number;
};

type ResumeQuestions = {
  status: QuestionsStatus; // `off`: this interview has none. `no_resume`: only the must-ask questions are asked. `not_started`: prepared when the interview time is set
  items: ResumeQuestionRead[]; // In order
  must_ask: number; // Questions that everyone gets
  planned: number; // Resume questions that fit the approved mix
  can_edit: boolean; // False once the interview has started
  job: BackgroundJobJobRead | null; // The latest AI request, or null
};

type ResumeQuestionUpdate = {
  asked_by?: InterviewerRole | null; // One of the interviewers of this interview
  body?: string | null; // min length 1, max length 5000
  follow_up?: string | null; // min length 1, max length 1000
  expected_points?: string[] | null; // max items 10
};

type ResumeRead = {
  application_id: string;
  filename: string;
  size: number; // Size in bytes
  uploaded_at: string; // ISO time
  match_status: MatchStatus; // `waiting`: being read. `unreadable`: the file has no text, so a person opens it. `failed`: could not be read, so open the file or run the match again
  match_score: number | null; // 0 to 100, only when `ready`. Not part of any other score
  items: ResumeMatchItem[]; // One per skill, when `ready`
  skills_changed: boolean; // Skills were added or removed after the match, so run it again
  is_simulated: boolean; // Matched by words, without AI
  note?: string; // default "A missing word does not mean a missing skill.". Show this under the match
};

type ResumeUploadResult = {
  files: ResumeFileRead[]; // In the order they were sent
  saved: number;
  not_saved: number;
};

type ReviewBulkItemResult = {
  application_id: string;
  ok: boolean;
  message: string; // Shown beside the person
  needs_confirmation?: boolean; // default false. Send this person again with `confirm: true`
  stage?: Stage | null; // The stage now, when ok
  version?: number | null; // The version now, when ok
};

type ReviewedRead = {
  reviewed_at: string | null; // ISO time
  reviewed_by: string | null; // Name
};

type ReviewedUpdate = {
  reviewed: boolean; // False takes the label away again
};

type ReviewerOption = {
  id: string; // User ID, for `user_ids`
  name: string;
  roles: string[]; // Names of the person's roles
};

type ReviewerOptions = {
  items: ReviewerOption[];
};

type ReviewersUpdate = {
  user_ids: string[]; // max items 200. The full list. An empty list removes everyone
};

type ReviewResult = 'concern' | 'no_problem' | 'not_sure';

type RoundAnalytics = {
  started: number;
  finished: number; // The others stopped here or are still busy
  average_score: number | null; // 0 to 100; null when hidden or none
  below_pass_mark: number | null; // Null when hidden
  step_id: string;
  job_id: string;
  kind: StepKind;
  name: string;
  position: number; // Order in its job, from 0
};

type RoundBrief = {
  kind: StepKind;
  name: string;
  minutes: number;
  weight: number;
};

type RoundContentUpdate = {
  updated_at: string; // ISO time. `campaign_updated_at` exactly as received. 409 when someone else saved in the meantime
  content: WorkTaskContentInput | DiscussionContent;
};

type RoundOption = {
  kind: StepKind;
  name: string;
  reason: string;
  skill_ids: string[];
};

type RoundRead = {
  id: string;
  kind: StepKind;
  name: string;
  reason: string; // Why AI suggested it. Empty when a person added it
  skill_ids: string[]; // Skills of this job that it checks
  topics: string[];
  approved_at: string | null; // ISO time. When a person approved its content, or null
  position: number; // 0 for the first round
  minutes: number;
  weight: number; // Share of the overall score in percent
  pass_mark: number; // Only adds a label. It never moves anyone
  monitoring: Monitoring;
  interview_setup: InterviewSetup | null; // Only for `interview`: the interviewers and the mix of questions
  notice_version: number; // Goes up when monitoring changes
  content: WorkTaskContent | DiscussionContent | null; // Only for a round without questions, once written
  test_questions: TestQuestionRead[]; // Only for `test`
  interview_questions: InterviewQuestionRead[]; // Only for `interview`
  has_edits: boolean; // A person changed its content. Ask before replacing it with new suggestions
  problems: string[]; // What it needs before it can be approved
  warnings: string[]; // Worth a look, such as questions that do not fit the time. They never block the approval
  can_run: boolean; // False while candidates cannot take this kind of round on Verviq. It can be finalised, but blocks publishing
  writing_job: BackgroundJobJobRead | null; // The latest request to write the content, or null
  checking_job: BackgroundJobJobRead | null; // NEW. The latest check of the hidden tests of a project, or null
};

type RoundRequestCreate = {
  request: string; // min length 2, max length 300. The round in HR's own words
};

type RoundRequestRead = {
  job_id: string;
  status: BackgroundJobJobStatus;
  error_code: string;
  request: string;
  options: RoundOption[]; // Empty until `done`, then the kind of round that fits best. Its `reason` says what it cannot cover. Add it with `PUT /campaigns/{campaign_id}/steps`
};

type RowStatus = 'ready' | 'problem';

type RuleName = 'degree' | 'graduation_year' | 'marks' | 'experience' | 'location';

type RuleOverrideRead = {
  application_id: string;
  rule_result: RuleResult; // Does not change by accepting
  rule_reasons: RuleReason[];
  rule_override_reason: string;
  rule_override_by: string; // ID of the person who accepted
  rule_override_by_name: string;
};

type RuleReason = {
  rule: RuleName;
  result: RuleResult; // `not_met`, or `unknown` when missing
  expected: string; // Ready to show, such as `At least 60%`
  actual: string; // The given value. Empty when missing
};

type RuleResult = 'met' | 'not_met' | 'unknown';

type RulesUpdate = {
  updated_at: string; // ISO time. `setup.updated_at` exactly as received, without shortening it. 409 when someone else saved in the meantime
  degrees?: string[]; // max items 30
  year_from?: number | null; // min 1950, max 2100
  year_to?: number | null; // min 1950, max 2100
  min_marks?: number | string | null; // min 0, max 100
  min_experience?: number | string | null; // min 0, max 60
  locations?: string[]; // max items 30
};

type RunRead = {
  id: string; // NEW
  question_id: string; // NEW
  status: RunStatus; // NEW. `running`: load again every second. `failed`: offer to run again
  message: string; // Show this to the candidate
  compile_error: string; // NEW. Only for Java and C++. Then `results` is empty
  results: RunResult[]; // Empty until the status is `done`
};

type RunRequest = {
  question_id: string;
  language: CodeLanguage;
  code: string; // min length 1, max length 50000
  custom_input?: string | null; // NEW. max length 5000. The candidate's own input. Without it, the examples are used
};

type RunResult = {
  input: string;
  expected: string | null; // Null for the candidate's own input
  output: string; // What the program printed, cut when very long
  error: string; // NEW. Error text of the program, or empty
  status: TestStatus; // NEW
  passed: boolean;
};

type RunStatus = 'running' | 'done' | 'failed';

type SampleTest = {
  input: string;
  output: string;
};

type SavedAnswer = {
  question_id: string;
  value: Record<string, unknown>; // `{"option": 1}`, `{"text": ""}` or `{"language": "", "code": ""}`
  saved_at: string; // ISO time
};

type SavedQuestionRead = {
  type: QuestionType;
  body: string;
  marks: number;
  options: string[]; // Empty unless `choice`
  correct_option: number | null; // Index from 0, or null
  expected_points: string[];
  code: CodeContent | null; // Null unless `code`
  id: string;
  skill: string; // Skill name it was saved with
};

type SaveQuestionRequest = {
  question_id: string; // A test question of any campaign
};

type ScoreGuide = {
  low?: string; // max length 1000
  middle?: string; // max length 1000
  high?: string; // max length 1000
};

type ScoreRange = {
  lowest: number;
  highest: number;
  candidates: number;
};

type ScoreStatus = 'complete' | 'incomplete' | 'not_started';

type ScoreSummary = {
  status: ScoreStatus; // `incomplete`: a step is not finished or an answer has no mark
  total: number | null; // 0 to 100, only when `status` is `complete`
  steps: StepScore[]; // Without the steps that were left out
  skills: SkillScore[];
  below_pass_mark: string[]; // Kinds of the steps below their pass mark, such as `test`
};

type SecondTryRead = {
  step_id: string;
  step_kind: StepKind;
  offered_by: string | null; // Name
  offered_at: string; // ISO time
};

type SecondTryRequest = {
  step_id: string;
  window?: WindowInput | null; // Required for the interview, else ignored
};

type SecondTryResult = {
  id: string;
  application_id: string;
  step_id: string;
};

type SectionLead = {
  role: InterviewerRole; // Each role can be used once
  section: string; // min length 1, max length 120. Name of the part
  focus?: string; // max length 300. What to concentrate on. Can be empty
  minutes?: number | null; // min 3, max 90. Time of this part. Null: a share of the round by its questions
  weight?: number | null; // min 0, max 100. Share of the interview score in percent. Set it for every part, together 100, or for none. None: the weights of the skills decide
  max_questions?: number | null; // min 1, max 20. Most questions in this part. The must-ask ones are always asked, so it only limits those about the resume. Null: no limit
  max_follow_ups?: number; // default 1. min 0, max 1. After each answer: 0 or 1
  name?: string; // max length 60. What the interviewer is called. Empty: standard
  voice?: InterviewerVoice | null; // Null: the standard voice of the role
  tone?: Tone | null; // Null: friendly for HR, neutral for the others
  strictness?: Strictness; // default "medium". How much the interviewer asks for detail
  extra_question_skill?: string; // max length 120. Name of a skill of this job. In a voice call AI makes up one more question about it when time is left. Empty: only prepared questions
};

type SessionList = {
  items: SessionRead[];
};

type SessionRead = {
  id: string;
  attempt_id: string;
  status: SessionStatus;
  end_reason: string | null;
  recording_mode: VoiceInterviewRecordingMode;
  started_at: string | null; // ISO time
  ended_at: string | null; // ISO time
  evaluation_status: EvaluationStatus;
};

type SessionRequest = {
  token: string; // min length 20, max length 200. From the personal link, after `#token=`
};

type SessionState = {
  session_id: string | null; // Null before the first join
  status: SessionStatus | null;
  end_reason: string | null;
  is_saved: boolean; // Every answer was handed in
  questions: CandidateQuestionRead[];
  chat: ChatRead[];
  server_now: string; // ISO time
};

type SessionStatus = 'ready' | 'live' | 'finished' | 'failed' | 'no_show';

type SetupStep = 'job' | 'suggestions' | 'rounds' | 'questions' | 'review';

type SkillAssessment = {
  skill: string;
  level: 'strong' | 'adequate' | 'limited' | 'not_shown';
  evidence: string;
  reason: string;
};

type SkillFinding = {
  skill_id: string;
  name: string;
  weight: number;
  score: number | null;
  group: SkillGroup | null; // `strength`: 80 or more. `worth_exploring`: below 60, or a step is finished and there is no answer for this skill
  no_evidence: boolean; // No answer for this skill counts yet
  quote: string | null; // Best exact words from an answer
  attempt_id: string | null; // Where the quote comes from
  question_id: string | null; // Test question of the quote
  turn_id: string | null; // Interview question of the quote
  criterion: number | null; // NEW. Line of the scoring guide of the quote, from 0
  question: string | null; // Text of that question
};

type SkillGroup = 'strength' | 'worth_exploring';

type SkillInput = {
  id?: string | null; // Left out for a new skill
  name: string; // min length 1, max length 120
  need: SkillNeed;
  weight: number; // min 0, max 100
  topics?: string[] | null; // max items 10. Left out or null keeps the saved list
  proof?: Proof | null; // Left out or null keeps the saved choice
  score_guide?: ScoreGuide | null; // Left out or null keeps the saved text
};

type SkillItem = {
  name: string;
  from_resume?: boolean; // default false. True: show `From resume`. False: `Added by you`
};

type SkillLevel = {
  skill_id: string;
  name: string;
  ai_score: number | null; // 0 to 100. Null when `marks_hidden`
  ai_level: number | null; // `ai_score` / 20 rounded, 1 to 5, to compare with the ratings
};

type SkillNeed = 'required' | 'preferred';

type SkillRating = {
  skill_id: string;
  value: number; // 1 to 5
  note: string;
};

type SkillRatingInput = {
  skill_id: string;
  value: number; // min 1, max 5
  note?: string; // max length 2000. Why this rating
};

type SkillRead = {
  id: string;
  name: string;
  need: SkillNeed;
  weight: number; // Share in percent. All skills together make 100
  reason: string; // Why AI suggested it. Empty when a person added it
  topics: string[]; // What the skill covers
  proof: Proof | null; // How to prove it, which decides the kind of round. `know`: test, `explain`: interview, `make`: work_task. Null when nobody chose
  score_guide: ScoreGuide;
  position: number;
};

type SkillRef = {
  skill_id: string;
  name: string;
};

type SkillScore = {
  skill_id: string;
  name: string;
  score: number | null; // 0 to 100. Null without answers, or while one needs a mark
};

type SkillsUpdate = {
  updated_at: string; // ISO time. `setup.updated_at` exactly as received, without shortening it. 409 when someone else saved in the meantime
  skills: SkillInput[]; // max items 20. The full list in order. A saved skill that is not in it is removed, together with its questions
};

type SpeakerAnalysisStatus = 'unavailable' | 'waiting' | 'ready' | 'failed';

type Stage = 'applied' | 'test' | 'interview' | 'work_task' | 'group_discussion' | 'selected' | 'rejected';

type StageCounts = {
  applied?: number; // default 0
  test?: number; // default 0
  interview?: number; // default 0
  work_task?: number; // NEW. default 0
  group_discussion?: number; // NEW. default 0
  selected?: number; // default 0
  rejected?: number; // default 0
};

type StatusUpdate = {
  status: CampaignStatus; // `paused`, `published` (resume) or `closed`. A closed campaign cannot open again
};

type StepAnalytics = {
  started: number;
  finished: number; // The others stopped here or are still busy
  average_score: number | null; // 0 to 100; null when hidden or none
  below_pass_mark: number | null; // Null when hidden
  kind: StepKind;
};

type StepInput = {
  id?: string | null; // Left out for a new round
  kind: StepKind; // Changing the kind of a saved round removes its content
  name?: string | null; // min length 1, max length 120. A new round without a name gets the name of its kind
  skill_ids?: string[] | null; // max items 20. Skills of this job that the round checks
  topics?: string[] | null; // max items 10
  minutes: number; // min 5, max 90
  weight: number; // min 0, max 100. With one round this is always saved as 100
  pass_mark: number; // min 0, max 100
};

type StepKind = 'test' | 'interview' | 'work_task' | 'group_discussion';

type StepRead = {
  id: string;
  kind: StepKind;
  name: string;
  reason: string; // Why AI suggested it. Empty when a person added it
  skill_ids: string[]; // Skills of this job that it checks
  topics: string[];
  approved_at: string | null; // ISO time. When a person approved its content, or null
  position: number; // 0 for the first round
  minutes: number;
  weight: number; // Share of the overall score in percent
  pass_mark: number; // Only adds a label. It never moves anyone
  monitoring: Monitoring;
  interview_setup: InterviewSetup | null; // Only for `interview`: the interviewers and the mix of questions
  notice_version: number; // Goes up when monitoring changes
};

type StepRef = {
  id: string;
  kind: StepKind;
  name: string; // NEW. A job can have several rounds of the same kind
};

type StepResult = {
  step_id: string;
  kind: StepKind;
  name: string; // NEW
  minutes: number;
  weight: number; // Share of the overall score in percent
  pass_mark: number;
  score: number | null; // Null when hidden, not finished or unmarked
  below_pass_mark: boolean; // False while marks are hidden
  finished: boolean;
  answers_to_mark: number; // Answers of the counted try without mark
  not_asked: number; // Must-ask questions of the counted interview that were never asked. Above 0: show `Not asked, the time ran out` instead of a score
  left_out: boolean; // True: this step does not count
  left_out_reason: string | null; // Null for interviewers
  left_out_by: string | null;
  left_out_at: string | null; // ISO time
};

type StepScore = {
  step_id: string;
  kind: StepKind;
  name: string; // NEW
  score: number | null; // 0 to 100. Null while the step is not finished or needs a mark
  below_pass_mark: boolean; // Only a label; it never moves anyone
  not_asked?: number; // default 0. Must-ask questions that were never asked, because the time was over or the candidate ended early. Above 0 there is no score: it is not a zero
};

type StepsUpdate = {
  updated_at: string; // ISO time. `setup.updated_at` exactly as received, without shortening it. 409 when someone else saved in the meantime
  steps: StepInput[]; // min items 1, max items 10. The full list, in the order candidates take them. A saved round that is not in it is removed, together with its content
};

type Strictness = 'low' | 'medium' | 'high';

type SubmitAs = 'text' | 'file' | 'link' | 'code' | 'project';

type SubmitRead = {
  state: AttemptState;
  submitted_at: string; // ISO time
  warnings_to_explain: number; // Open the explanation screen when it is more than 0
};

type SubmittedBy = 'candidate' | 'time' | 'team';

type Support = {
  extra_time: boolean; // Minutes x 1.5
  text_only: boolean; // No voice
  camera_off: boolean; // No camera checks
};

type TeamRating = {
  skill_id: string;
  average: number; // 1 to 5
  people: number;
};

type TeamRequest = {
  kind: RequestKind;
  id: string | null; // ID of the help request, attempt or deletion request to act on. Null for the two about the interview time
  is_open: boolean; // False: already answered, shown for reference
  created_at: string; // ISO time
  help_type?: HelpType | null;
  help_status?: HelpStatus | null;
  note?: string; // The candidate's words
  reply?: string; // The team's answer
  meeting_url?: string | null;
  step_kind?: StepKind | null;
};

type TemplateCreate = {
  name: string; // min length 1, max length 120
  campaign_id: string;
  job_id: string; // Every part of this job must be approved
};

type TemplateInterviewQuestion = {
  skill_id: string;
  asked_by: InterviewerRole;
  body: string; // min length 1, max length 5000
  follow_up?: string; // default "Can you give one example?". min length 1, max length 1000
  expected_points?: string[]; // max items 10
  difficulty?: Difficulty; // default "medium"
  answer_seconds?: number | null; // min 30, max 300
  source: QuestionSource;
};

type TemplateItem = {
  id: string; // Send it as `template_id`
  name: string;
  notes: string; // Only for ready-made ones, or empty
  is_ready_made: boolean; // By Verviq: cannot be renamed or deleted
  job_title: string;
  skills: string[]; // Names, in order
  rounds: RoundBrief[];
  created_by: string | null; // Name, or null for ready-made ones
  created_at: string | null; // ISO time. Null for ready-made ones
};

type TemplateJob = {
  title?: string; // max length 255
  description?: string; // max length 20000
  industry?: string; // max length 200
  requirements?: string[]; // max items 20. What a person must have. AI makes these must-have skills
  department?: string; // max length 100
  employment_type?: EmploymentType | null;
  experience_min?: number | null; // min 0, max 60
  experience_max?: number | null; // min 0, max 60
};

type TemplateLibrary = {
  items: TemplateItem[]; // Results on this page
  total: number; // Number of results on all pages
  page: number; // Page number, starting at 1
  page_size: number; // Most results on one page
  ready_made: TemplateItem[]; // Always the same three, on every page. Not counted in `total`
};

type TemplateList = {
  items: CampaignTemplateRead[];
};

type TemplateRead = {
  id: string; // Send it as `template_id`
  name: string;
  notes: string; // Only for ready-made ones, or empty
  is_ready_made: boolean; // By Verviq: cannot be renamed or deleted
  job_title: string;
  skills: string[]; // Names, in order
  rounds: RoundBrief[];
  created_by: string | null; // Name, or null for ready-made ones
  created_at: string | null; // ISO time. Null for ready-made ones
  setup: TemplateSetup; // Includes the answers of the questions
};

type TemplateRound = {
  kind: StepKind;
  name: string; // max length 120
  reason?: string;
  skill_ids: string[];
  topics?: string[]; // max items 10
  minutes: number; // min 5, max 90
  weight: number; // min 0, max 100
  pass_mark: number; // min 0, max 100
  interview_setup?: InterviewSetup | null; // Only for `interview`
  content?: WorkTaskContent | DiscussionContent | null; // Only for `work_task` and `group_discussion`
  test_questions?: TemplateTestQuestion[];
  interview_questions?: TemplateInterviewQuestion[];
};

type TemplateSetup = {
  job: TemplateJob;
  skills: TemplateSkill[]; // max items 20
  rounds: TemplateRound[]; // max items 10
};

type TemplateSkill = {
  id: string; // Only connects the parts of this template
  name: string; // min length 1, max length 120
  need: SkillNeed;
  weight: number; // min 0, max 100
  reason?: string;
  topics?: string[]; // max items 10
  proof?: Proof | null;
  score_guide?: ScoreGuide; // default {"low": "", "middle": "", "high": ""}
};

type TemplateStep = {
  kind: StepKind;
  minutes: number;
  weight: number; // Share of the overall score in percent
  pass_mark: number;
};

type TemplateTestQuestion = {
  type: QuestionType;
  body: string; // min length 1, max length 5000
  marks: number; // min 1, max 100. Weight of this question inside the test
  options?: string[]; // max items 6. Only for `choice`: 2 to 6 different options
  correct_option?: number | null; // min 0. Only for `choice`: index of the correct option, starting at 0
  expected_points?: string[]; // max items 10. What a good answer covers. Not used for `choice`
  code?: CodeContent | null; // Required for `code`
  skill_id: string;
  source: QuestionSource;
};

type TemplateUpdate = {
  name: string; // min length 1, max length 120
};

type TestAnswerRead = {
  question_id: string;
  type: QuestionType;
  skill_id: string;
  body: string;
  shown_number: number; // NEW. Which question it was for this person, from 1. Everyone gets their own order, so `Question 3` in a warning is the one with `shown_number` 3
  marks: number; // Weight inside the test
  options: string[];
  correct_option: number | null; // Index in `options`. Null when `marks_hidden` is true
  expected_points: string[];
  answer: Record<string, unknown> | null; // `{"option": 1}`, `{"text": ""}` or `{"language": "", "code": ""}`; null when left empty
  saved_at: string | null; // ISO time
  mark: MarkRead | null; // Null when hidden or not finished
  code_result: CodeResult | null; // NEW. Only for `code`: the hidden tests. Null when hidden, not run yet, or when a person has to mark it
};

type TestQuestionChanged = {
  campaign_updated_at: string; // ISO time. The campaign's new `updated_at`. Send this one with the next change of the setup
  question: TestQuestionRead;
};

type TestQuestionCreate = {
  type: QuestionType;
  body: string; // min length 1, max length 5000
  marks: number; // min 1, max 100. Weight of this question inside the test
  options?: string[]; // max items 6. Only for `choice`: 2 to 6 different options
  correct_option?: number | null; // min 0. Only for `choice`: index of the correct option, starting at 0
  expected_points?: string[]; // max items 10. What a good answer covers. Not used for `choice`
  code?: CodeContent | null; // Required for `code`
  step_id?: string | null; // The round it belongs to. It can be left out when the job has one round of this kind
  skill_id: string; // A skill of one of the jobs. The question belongs to that job
};

type TestQuestionRead = {
  type: QuestionType;
  body: string;
  marks: number;
  options: string[]; // Empty unless `choice`
  correct_option: number | null; // Index from 0, or null
  expected_points: string[];
  code: CodeContent | null; // Null unless `code`
  id: string;
  step_id: string | null; // The round it belongs to
  skill_id: string;
  source: QuestionSource; // `ai`: suggested, `person`: written here, `bank`: a saved question
  approved_at: string | null; // ISO time. Null while it is a draft
  position: number;
};

type TestQuestionsChanged = {
  campaign_updated_at: string; // ISO time. The campaign's new `updated_at`. Send this one with the next change of the setup
  test_questions: TestQuestionRead[]; // Every test question of the job, in order
};

type TestQuestionUpdate = {
  skill_id?: string | null; // A skill of the same job. Cannot be null
  type?: QuestionType | null; // Cannot be null
  body?: string | null; // min length 1, max length 5000. Cannot be null
  marks?: number | null; // min 1, max 100. Cannot be null
  options?: string[] | null; // max items 6. Only for `choice`: 2 to 6 different options
  correct_option?: number | null; // min 0. Only for `choice`: index of the correct option, starting at 0
  expected_points?: string[] | null; // max items 10. What a good answer covers. Not used for `choice`
  code?: CodeContent | null; // Required for `code`
};

type TestResult = {
  name: string;
  passed: boolean;
  error: string; // Empty when it passed
};

type TestStatus = 'passed' | 'wrong_output' | 'too_slow' | 'crashed' | 'finished';

type TextAnswer = {
  text: string; // max length 10000
};

type Tone = 'friendly' | 'neutral' | 'formal';

type TopicRead = {
  id: string;
  title: string;
  description: string;
  field: WorkField | null; // Null: fits every field of work
  level: Level;
  minutes: number;
  created_at: string; // ISO time
};

type TranscriptLineRead = {
  id: string;
  speaker: 'candidate' | 'agent';
  name: string;
  text: string;
  was_interrupted: boolean;
  started_at: string; // ISO time
  ended_at: string; // ISO time
};

type TranscriptRead = {
  session: SessionRead;
  questions: QuestionRead[];
  lines: TranscriptLineRead[];
  chat: ChatRead[];
};

type TurnAnswerRequest = {
  text: string; // max length 10000. Empty text skips the question
  request_id: string; // min length 8, max length 64. Create one for each answer and keep it when sending again. The same ID adds nothing and returns the same next question
};

type TurnAnswerResult = {
  state: AttemptState; // `submitted` when the interview is over
  next: TurnQuestion | null; // The next question, or null when the interview is over
  progress: InterviewProgress;
};

type TurnKind = 'question' | 'follow_up' | 'own_answer';

type TurnQuestion = {
  id: string;
  asked_by: InterviewerRole; // Which interviewer is speaking
  kind: TurnKind; // `own_answer` is about the candidate's own test answer. Everyone who has one gets it
  body: string; // The question. Show it as text, never as HTML
};

type UploadCheck = {
  rows: UploadRowRead[];
  ready: number; // Rows that would be added
  with_problems: number; // Rows that would be skipped
};

type UploadRequest = {
  job_id?: string | null; // The job everyone in the list is added for. Required when the campaign has more than one active job
  rows: UploadRow[]; // min items 1, max items 1000. The rows without the header line. Send every value as text, and an empty text when it is missing
};

type UploadResult = {
  added: number;
  skipped: number;
  skipped_rows: UploadRowRead[]; // Not added, with the reasons
};

type UploadRow = {
  name?: string; // max length 2000. Required, or the row has a problem
  email?: string; // max length 2000. Required, or the row has a problem
  phone?: string; // max length 2000
  degree?: string; // max length 2000
  year?: string; // max length 2000. Graduation year, such as `2026`
  marks?: string; // max length 2000. Percent, such as `78.5` or `78%`
  experience?: string; // max length 2000. Years, such as `2.5`
  location?: string; // max length 2000
  source?: string; // max length 2000. Where the person came from, such as `REFERRAL`, `LinkedIn` or `Job portal`. Send `HR_MANUAL` for someone added by hand. Empty means `CSV_IMPORT`
};

type UploadRowRead = {
  row: number; // Position in the list, from 1
  name: string;
  email: string;
  status: RowStatus;
  problems: string[]; // Ready to show, such as `The name is missing`. Empty when ready
};

type VersionRequest = {
  updated_at: string; // ISO time. `campaign_updated_at` exactly as received. 409 when someone else saved in the meantime
};

type VoiceInterviewRecordingMode = 'off' | 'audio' | 'video';

type WarningCreate = {
  client_id: string; // min length 1, max length 64. Created in the browser. The same ID is saved only once
  type: WarningType;
  happened_at: string; // ISO time. With a timezone. Moved into the attempt's time when outside it
  seconds?: number | null; // min 0, max 86400. How long it lasted
  characters?: number | null; // min 0, max 10000000. How many characters were copied or pasted. Never send the text
  place?: string; // max length 120. Where, such as `Question 3`
};

type WarningList = {
  items: WarningRead[]; // Oldest first, from every try
  to_check: number;
};

type WarningRead = {
  id: string;
  attempt_id: string;
  attempt_number: number;
  step_kind: StepKind;
  type: WarningType;
  happened_at: string; // ISO time
  seconds: number | null; // How long, when known
  characters: number | null; // How many were copied or pasted
  place: string; // Such as `Question 3`
  explanation: string | null; // The candidate's words
  review: WarningReview | null; // Null until someone checked it
  review_note: string | null;
  reviewed_by: string | null; // Name
  reviewed_at: string | null; // ISO time
};

type WarningReview = 'concern' | 'no_problem' | 'not_sure';

type WarningReviewRequest = {
  review: WarningReview;
  note?: string; // max length 2000. Required for `concern`. Only the team sees it
};

type WarningReviewResult = {
  id: string;
  application_id: string;
  review: WarningReview;
  review_note: string | null;
  reviewed_by_id: string;
  reviewed_by_name: string;
  reviewed_at: string; // ISO time
};

type WarningsCreate = {
  items: WarningCreate[]; // min items 1, max items 50
};

type WarningsSaved = {
  saved: number; // New warnings. Repeats, and the same type within 2.5 seconds, are left out. Remove all sent warnings from the browser's list in any case
};

type WarningType = 'left_screen' | 'other_window' | 'closed_full_screen' | 'copied' | 'pasted' | 'no_face' | 'many_faces';

type WindowInput = {
  starts_at: string; // ISO time. With a timezone
  ends_at: string; // ISO time. With a timezone. In the future, after `starts_at`, and at most 60 days after it
  time_zone: string; // max length 64. IANA timezone shown to the candidate
};

type WindowResult = {
  window: InterviewWindowRead | null; // Null when no time was offered yet
};

type WindowSaved = {
  window: InterviewWindowRead;
  message_queued: boolean; // False when `notify` is false, or when the same times were already sent
};

type WindowState = 'upcoming' | 'open' | 'passed';

type WindowUpdate = {
  starts_at: string; // ISO time. With a timezone
  ends_at: string; // ISO time. With a timezone. In the future, after `starts_at`, and at most 60 days after it
  time_zone: string; // max length 64. IANA timezone shown to the candidate
  notify?: boolean; // default true. Send the candidate an email
  message?: string | null; // max length 5000. Edited email text. Leave it out to send the template. The personal link is added in both cases
};

type WorkField = 'it' | 'management' | 'law' | 'commerce' | 'marketing_sales' | 'design' | 'engineering' | 'education' | 'healthcare';

type WorkFileRead = {
  id: string;
  filename: string;
  mime_type: string;
  size: number; // In bytes
};

type WorkRead = {
  text: string;
  link: string;
  language: string;
  code: string;
  files: WorkFileRead[]; // Oldest first
  project_files: ProjectFile[];
  saved_at: string | null; // ISO time. Null when nothing was written
};

type WorkSave = {
  text?: string; // max length 10000
  link?: string; // max length 2000. A full web address
  language?: CodeLanguage | null; // Only with `code`
  code?: string; // max length 50000
  project_files?: ProjectFile[]; // max items 40. Every file of the project, also the unchanged ones
};

type WorkSaved = {
  saved_at: string; // ISO time
};

type WorkTaskContent = {
  kind: 'work_task';
  brief: string; // min length 1, max length 5000. Read by the candidate
  attachments?: Attachment[]; // max items 5. Files for the candidate, such as a logo or a list. New content by AI keeps them
  submit_as: SubmitAs[]; // min items 1, max items 5. Any one is enough
  file_types?: FileType[]; // max items 4. Only with `file`
  project?: ProjectContent | null; // Only with `project`. Choose from `GET /project-kits`
  criteria: Criterion[]; // max items 10. The scoring guide. All marks together must make 100 to approve it
};

type WorkTaskContentInput = {
  kind: 'work_task';
  brief: string; // min length 1, max length 5000. Read by the candidate
  attachments?: Attachment[]; // max items 5. Files for the candidate, such as a logo or a list. New content by AI keeps them
  submit_as: SubmitAs[]; // min items 1, max items 5. Any one is enough
  file_types?: FileType[]; // max items 4. Only with `file`
  project?: ProjectContent | null; // Only with `project`. Choose from `GET /project-kits`
  criteria: Criterion[]; // max items 10. The scoring guide. All marks together must make 100 to approve it
};

type WorkTaskRead = {
  attempt_id: string;
  state: AttemptState;
  brief: string; // Plain text. Empty after submitting
  submit_as: SubmitAs[]; // Show only these. Any one is enough
  file_types: FileType[];
  accepted_extensions: string[]; // For the file picker, such as `.pdf`
  project: ProjectTask | null; // Only when `submit_as` has `project`. Null after submitting
  attachments: WorkFileRead[]; // Files that HR gives to the candidate. Download one with `GET /candidate/attempts/{attempt_id}/attachments/{file_id}/link`. Empty after submitting
  max_files?: number; // default 5
  work: WorkRead;
  server_now: string; // ISO time
  deadline_at: string; // ISO time
};
```
