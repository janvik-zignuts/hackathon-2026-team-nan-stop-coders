# Work task kinds: change 01, the kind is chosen in Rounds and tests are checked

- **Date:** 2026-12-26
- **Status:** built on `feat/work-task-kinds`; not merged, not deployed and not tested live. Needs the migration `f4a8d1c7b3e6`
- **Changes:** the work task of [campaign flow change 16](2026-12-26-campaign-flow-change-16.md) and the projects of [change 09](2026-12-26-campaign-flow-change-09.md)
- **Permission:** `campaigns.update` for every rounds API below
- **Paths:** start with `/api/v1`. Every answer is `{status_code, message, data}`

The "kind" of a work task is how people hand it in: `submit_as`.

## Before and after

| | Before | After |
|---|---|---|
| Kind of a work task | Only in the content, so empty until the task is written | On the round itself. AI suggests it with the rounds, and `reason` says why |
| AI writes the task | AI could pick any kind | AI writes only the kind of the round |
| `code` and `project` | Could be combined with others | Each stands alone |
| Tests of a coding problem | Never checked | Checked with a saved solution, as for a project |
| Check after a change | By hand, only for a project | By itself, for code and projects. Also by hand |
| Interview time slot | Could be shorter than the round | At least as long as the round |
| Phone in HR's form and import | Any text, such as "abc" | Same rule as the public apply form |
| Match on the new candidate form | A % from equal skill names, often wrong | No % until the candidate is saved |

## APIs

| API | Operation | Change |
|---|---|---|
| `PUT /campaigns/{campaign_id}/steps` | `save_campaign_steps` | Each step can send `submit_as` |
| `POST /rounds/{step_id}/suggestions` | `suggest_round_content` | Writes only the kind of the round. `number_of_problems` only for `code` |
| `PUT /rounds/{step_id}/content` | `save_round_content` | `content.submit_as` also becomes the kind of the round. New `solution` for each coding problem |
| `POST /rounds/{step_id}/project/check` | `check_round_project` | Now also checks `code`. The path stays the same |
| `POST /rounds/{step_id}/approval` | `approve_round` | 409 while `check_problems` is not empty |
| `GET /project-kits` | `list_project_kits` | No change. `can_run: false` means: do not offer projects |
| Every API that returns a round | | New `submit_as` |

## Fields

| Field | Type | Meaning |
|---|---|---|
| `submit_as` on a round | List of `text`, `file`, `link`, `code`, `project` | Empty: another kind of round, or not chosen yet |
| `content.kind_note` | Text | One sentence when AI thinks another kind fits better. HR decides |
| `content.code_tasks[].solution` | `{language, code}` or null | A right answer, used to check the tests. Only for HR, never shown to candidates |
| `content.code_tasks[].test_count` | Number or null | Set by the server. A number: checked, and all tests pass. Null: not checked, or the check failed |
| `content.code_tasks[].check_problems` | List of texts | Set by the server. What is wrong with the tests |
| `content.project.test_count`, `content.project.check_problems` | Same | Already there |
| `checking_job` on a round | Background job or null | Already there. The check is running while its `status` is `queued` or `running` |

Allowed kinds: `["code"]`, `["project"]`, or any mix of `text`, `file` and `link`. Anything else gives 422.

## 1. Rounds page

Files, in `frontend/src/features/campaigns/`: `components/setup/roundsStep.tsx`, `roundTaskFields.tsx`, `handInFields.tsx`, `schema.ts`, `types.ts`, `api/hooks/useSaveSteps.ts`.

**Show**

- The kind and `reason` on each work task. Use `submit_as` of the round, not of its content.
- "Not chosen yet how people hand it in" when `submit_as` is empty.
- When HR adds a work task by hand, make them choose a kind before saving. The API does not require it, so that older clients still work.
- Choosing `code` or `project` clears every other choice. Choosing `text`, `file` or `link` clears `code` and `project`.
- When `GET /project-kits` has `can_run: false`, hide `project`. Keep showing it on a round that already has it. Today `handInFields.tsx` only disables it.

**Send** `PUT /campaigns/{campaign_id}/steps?job_id=…`

```json
{
  "updated_at": "2026-12-26T09:30:00Z",
  "steps": [
    {
      "id": "step_example_1",
      "kind": "work_task",
      "name": "Build a small API",
      "skill_ids": ["skill_example_1"],
      "topics": [],
      "minutes": 60,
      "weight": 40,
      "pass_mark": 60,
      "submit_as": ["project"]
    }
  ]
}
```

- Leaving out `submit_as` keeps the saved kind. An empty list means that AI chooses when it writes the task.
- **Changing the kind of a round with content removes that content**, with its attachments and approval. Changing the kind also opens the approval of the rounds again and empties `reason`, so hide an empty reason. Ask first, for example: "Change how people hand it in? The task you have now is removed." Send only after "Yes".
- `useSaveSteps.ts` saves the content right after the rounds. After a change of kind, do not send the old content again: it would set the old kind back.
- Add `submit_as` to `RoundInput` in `types.ts` and to `toRoundsPayload` in `schema.ts`. HR can then save a kind without a brief, so `roundsSchema` must not ask for the brief only because a kind is chosen.

**Answer**, one round, shortened

```json
{
  "id": "step_example_1",
  "kind": "work_task",
  "name": "Build a small API",
  "reason": "The job needs FastAPI, so people build a small API with several files.",
  "submit_as": ["project"]
}
```

## 2. Questions and tasks page

Files, in the same folder: `components/setup/roundsContentStep.tsx`, `workTaskPanel.tsx`, `projectEditor.tsx`, `askAi.tsx`, `schema.ts`, `types.ts`.

### Ask AI to write the task

`POST /rounds/{step_id}/suggestions?replace_edits=false&number_of_problems=2` answers 202 with a background job.

- Show the number of problems only when `submit_as` is `["code"]`. Leave the parameter out for every other kind.
- Show `content.kind_note` as a note above the task when it has text. Do not change the kind for HR.
- For a new task, start the form with `submit_as` of the round. Today `toWorkTaskInput` starts with `text` when there is no content.

### Save the task

`PUT /rounds/{step_id}/content`, shortened:

```json
{
  "updated_at": "2026-12-26T09:35:00Z",
  "content": {
    "kind": "work_task",
    "brief": "Solve the problem in the editor.",
    "attachments": [],
    "submit_as": ["code"],
    "file_types": [],
    "code_tasks": [
      {
        "title": "Add two numbers",
        "description": "Read two whole numbers from one line, and print their sum.",
        "starter": {"python": "# Read the input and print the answer\n"},
        "sample_tests": [{"input": "1 2", "output": "3"}],
        "hidden_tests": [{"input": "-4 4", "output": "0"}],
        "solution": {"language": "python", "code": "print(sum(map(int, input().split())))"}
      }
    ],
    "project": null,
    "criteria": [
      {"skill_id": "skill_example_1", "text": "Gives the right answers", "marks": 100, "by_tests": true, "problem": 1}
    ]
  }
}
```

- Saving replaces everything. Load `solution` into the form and send it back. Left out, the solution saved for the problem at the same place stays; `null` removes it.
- Add an editor for `solution`, with its language, to each coding problem. Label it "Only your team sees this".
- `test_count` and `check_problems` are set by the server. What the frontend sends for them does not count.

### Show the check of the tests

This is for each coding problem and for a project. The server checks by itself after AI writes the task, and after HR saves changed tests or a changed solution. Use the first row that fits:

| Condition | Show | Approve |
|---|---|---|
| `checking_job.status` is `queued` or `running` | "Checking…" | Blocked: the API gives 409 |
| `check_problems` is not empty | "What is wrong", with the list | Blocked: the API gives 409 |
| `test_count` is a number | "Checked: the tests work" | Allowed |
| Neither | "Not checked yet" | Allowed |

- While the check runs, follow the job with `useFollowAi`, then load the rounds again. `roundsContentStep.tsx` already collects `checking_job`.
- "Check again" sends `POST /rounds/{step_id}/project/check` without a body. Save first: it checks what is saved.
- `TestCheck` in `projectEditor.tsx` says "not checked yet" when `test_count` is null, even when `check_problems` has texts. Look at `check_problems` first, and use the same component for code.

A coding problem after a failed check, shortened:

```json
{
  "title": "Add two numbers",
  "solution": {"language": "python", "code": "print(sum(map(int, input().split())))"},
  "test_count": null,
  "check_problems": ["Hidden test 1: expects “1”, but the solution prints “0”"]
}
```

### Approve

`POST /rounds/{step_id}/approval` with `{"updated_at": "…"}`. When something is wrong, the 409 has the list:

```json
{
  "status_code": 409,
  "message": "Fix the tests or the solution of coding problem 1. They do not fit together.",
  "data": {"problems": ["Fix the tests or the solution of coding problem 1. They do not fit together"]}
}
```

Show all of `data.problems` and keep HR on the page. While a check is running, approving also gives 409, with the message "The tests are still being checked. Try again in a moment." and no list.

## 3. Interview time slot

Files, in `frontend/src/features/campaignOps/`: `components/windowFields.tsx`, `decisionPanel.tsx`, `bulkDecisionDialog.tsx`, `profile/stepsPanel.tsx`, `profile/windowPanel.tsx`, `schema.ts` (`checkWindow`), `display.ts`.

- The time from Opens to Closes must be at least the minutes of the round. A 45-minute interview needs a slot of 45 minutes or more.
- Say it under the fields: "This interview takes 45 minutes. Keep the slot open at least that long."
- Check it in `checkWindow` too, when the minutes of the round are known.
- Extra time that was approved for a person counts too: 45 minutes become 68. When several people are moved together, the longest time decides, and nobody is moved when the slot is too short.
- The group discussion has the same rule.
- Show the API's error at **Closes**. `display.ts` already links `window.ends_at` and `ends_at` to `endsAt`.

## 4. Phone number

Files, in `frontend/src/features/candidates/`: `schema.ts` (`phone: text(40)`), `components/candidateDetailFields.tsx`, `components/importRowFields.tsx`, `components/importTable.tsx`.

| Rule | Value |
|---|---|
| Characters | Digits, spaces and `+ - ( ) .` |
| Digits | At least 7 |
| Length | At most 40 |
| Message | "Please enter a phone number, such as +91 98765 43210." |

- Use the same check as `applySchema` in `frontend/src/features/candidatePortal/schema.ts`. Share it instead of copying it.
- An empty phone stays allowed where the phone is optional today.
- Show the error on the phone field: `body.phone`, or `body.items.<index>.phone` when several people are added. Remove "Value error, " from the start of the text when it is there.
- In an import the request does not fail. The row is not ready, and its `problems` say that the phone number is not correct.
- An older number that is not correct can stay while HR changes other details.

## 5. Match on the new candidate form

Frontend only. Files, in `frontend/src/features/candidates/`: `match.ts`, `components/matchPreview.tsx`, `components/candidateForm.tsx`.

- For a new candidate, hide the %, "x of y skills match" and the "Gap" badges. They compare exact names, while the real match is made by AI after saving.
- Show instead: "AI works out the match after you save."
- After saving, show the match from the API.

## Errors

| Status | When | What to do |
|---|---|---|
| 422 on `submit_as` | `code` or `project` together with another kind, or an unknown value | Show it at "How people hand it in" |
| 422 on `body.steps.<index>.submit_as` | A kind on another round than a work task, or a new `project` while projects cannot run | Show it at "How people hand it in" |
| 409 on saving the rounds | The kind changed while someone is at this round | Show the message |
| 409 on asking AI | A `project` round while projects cannot run | Show the message; HR can choose another kind |
| 422 on `query.number_of_problems` | The round is not `code` | Hide the number for this kind |
| 422 on `body.ends_at` or `body.window.ends_at` | The slot is shorter than the round: "This round takes 45 minutes. Choose a time slot of at least 45 minutes." | Show it at Closes |
| 422 on `phone` | Not a phone number | Show it at the phone field |
| 409 with `data.problems` | Approving while the tests are wrong or something is missing | Show the list |
| 409 with `data.needs_confirmation` | AI would replace changes made by a person | Ask, then send `replace_edits=true`. No change |
| 409 on the check | Nothing to check, code cannot run right now, or the job is finalised or open to candidates | Show the message. A round that is "Not checked yet" can still be approved |
| 409 on saving | Someone else saved first | Load again. No change |
| 503 on the check | Projects cannot run right now | Show the message. The round can still be approved as "Not checked yet" |

## Checklist

- [ ] `submit_as` in the types of a round, for reading and saving
- [ ] Kind and reason on the Rounds page; a kind is required for a work task added by hand
- [ ] `code` and `project` stand alone in `handInFields.tsx`
- [ ] Question before a change of kind that removes content, and no old content sent after it
- [ ] `project` hidden when `can_run` is false
- [ ] Number of problems only for `code`
- [ ] `kind_note` shown
- [ ] Solution editor for each coding problem; `solution` sent back on every save
- [ ] Four check states for code and project; list of `data.problems` on 409
- [ ] Slot error at Closes, in all four places that use `WindowFields`
- [ ] Phone rule in the form and the import
- [ ] No match % before the candidate is saved
- [ ] Solution, hidden tests and `check_problems` never on a candidate page

## Verification

Checked by reading the code only. Testing status: Not executed as per development instructions.
