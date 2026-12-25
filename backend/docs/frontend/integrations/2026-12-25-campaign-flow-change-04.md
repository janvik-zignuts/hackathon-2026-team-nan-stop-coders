# Campaign flow: change 04, from a job to finalised rounds

- **Date:** 2026-12-25
- **Status:** implemented on `feat/api-round-pipeline`; not merged or deployed; static checks only, not run
- **Changes:** [change 02](2026-12-25-campaign-flow-change-02.md)
- **Breaking changes:** yes, see below. Run `alembic upgrade head` first, and restart the worker.
- **Rules:** [round-pipeline.md](../../backend/logic/round-pipeline.md)

A round is called `step` in the API. Every endpoint needs `campaigns.update`. `{campaign_id}` paths take `?job_id=`, which can be left out when the campaign has one job.

## Screens

| # | Screen | Read | Ask AI (202) | Save | Approve |
|---|---|---|---|---|---|
| 1 | Job | `GET /campaigns/{campaign_id}` | None | `PATCH /campaigns/{campaign_id}` with `jobs[]` | None |
| 2 | Skills | the same, `setup.jobs[]` | `POST /campaigns/{campaign_id}/suggestions` | `PUT /campaigns/{campaign_id}/skills` | `POST /campaigns/{campaign_id}/approvals/skills` |
| 3 | Rounds | `GET /campaigns/{campaign_id}/rounds` | `POST /campaigns/{campaign_id}/rounds/suggestions` | `PUT /campaigns/{campaign_id}/steps` | `POST /campaigns/{campaign_id}/approvals/steps` |
| 4 | Content | the same | `POST /campaigns/{campaign_id}/rounds/content/suggestions` for all empty rounds, or `POST /rounds/{step_id}/suggestions` for one | see below | `POST /rounds/{step_id}/approval` |
| 5 | Final review | the same: `missing`, `publish_problems` | None | None | `POST /campaigns/{campaign_id}/finalisation` |
| 6 | Publish | `GET /campaigns/{campaign_id}/missing` | None | None | `POST /campaigns/{campaign_id}/publish` |

`DELETE /rounds/{step_id}/approval` and `DELETE /campaigns/{campaign_id}/finalisation` open them again.

## Job (screen 1)

`jobs[]` has two new optional fields, also in `POST /jobs` and `PATCH /jobs/{job_id}`:

| Field | Type | Rules |
|---|---|---|
| `industry` | string | Up to 200 characters. AI uses the organisation's industry when it is empty |
| `requirements` | list of strings | Up to 20, each up to 300 characters. What a person must have |

## Kinds of round

| `kind` | Name | Content | `can_run` today |
|---|---|---|---|
| `test` | Online test | `test_questions` | true |
| `interview` | AI interview | `interview_questions` | true |
| `roleplay` | Roleplay | `content` | false |
| `work_task` | Work task | `content` | false |
| `external` | External round | `content` | false |

A round with `can_run: false` can be edited, approved and finalised, but publishing is refused. Show `publish_problems` on the final review.

## Saving the rounds

`PUT /campaigns/{campaign_id}/steps` adds, changes, reorders and removes. Send the full list, 1 to 4 rounds:

```json
{
  "updated_at": "2026-12-25T10:00:00.123456Z",
  "steps": [
    {"id": "550e8400-e29b-41d4-a716-446655440000", "kind": "test", "name": "Product and market basics", "skill_ids": ["6fa459ea-ee8a-4ca4-894e-db77e160355e"], "topics": ["Pricing"], "minutes": 20, "weight": 40, "pass_mark": 50},
    {"kind": "roleplay", "name": "Pitch to a doubtful buyer", "skill_ids": ["7d444840-9dc0-41d1-b245-5ffdce74fad2"], "topics": [], "minutes": 15, "weight": 60, "pass_mark": 50}
  ]
}
```

- Always send the `id` of a saved round. Without it, a named round is new, and the old one is removed with its content.
- `minutes`: 5 to 90, or up to 480 for `external`.
- Changing `kind` removes the content of that round.

## Content (screen 4)

- **Test and interview:** the question APIs that exist already. `step_id` is new: send it when the job has two rounds of the same kind, otherwise 422. Questions now return `step_id`.
- **Another question from AI:** `POST /rounds/{step_id}/questions/{question_id}/suggestions`. The question keeps its ID.
- **The others:** `PUT /rounds/{step_id}/content` with `{"updated_at": ..., "content": {...}}`. `content.kind` is the kind of the round:

| `kind` | Fields |
|---|---|
| `roleplay` | `situation`, `character_name`, `character`, `opening_line`, `goal`, `criteria` |
| `work_task` | `brief`, `submit_as` (`text`, `file`, `link`, `code`), `file_types` (`pdf`, `image`, `document`, `sheet`), `criteria` |
| `external` | `instructions`, `criteria` (the scorecard) |

`criteria` is a list of `{"skill_id", "text", "marks"}`, up to 10. The marks must make 100 before approval.

Approving a round also approves its draft test questions. These endpoints, and finalising, take `{"updated_at": ...}` and return the same `data` as `GET /campaigns/{campaign_id}/rounds`.

## A round in HR's own words

1. `POST /campaigns/{campaign_id}/round-requests` with `{"request": "Figma test"}`: 202 with `job_id`.
2. `GET /round-requests/{job_id}` every few seconds until `status` is `done`. `options` has the closest kind, and always an `external` one.
3. HR chooses one. Add it to the list of `PUT /campaigns/{campaign_id}/steps`.

## Answers to handle

| Status | When | What to do |
|---|---|---|
| 202 | AI has started | Follow `GET /background-jobs/{job_id}`, then load again |
| Job failed, `setup_changed` | Someone edited while AI was working | Nothing was replaced. Offer to try again |
| 409, `data.needs_confirmation` | A person's changes would be replaced | Ask, then send `?replace_edits=true` |
| 409, `data.problems` | The round is not complete | Show the list |
| 409, `data.missing` | The job or campaign is not complete | `step` says which screen: `job`, `suggestions` (skills), `rounds`, `questions` (content), `review` |
| 409, other | Someone saved first, the job is finalised, or the part before it is not approved | Show the message, and load again |

## Breaking changes

| Before | Now |
|---|---|
| `POST /campaigns/{campaign_id}/suggestions` made skills, steps and questions | Only the skills, and who can apply. Rounds and content have their own requests |
| A new job had a test and an interview from the template | A new job has no rounds. `steps` of a template is only an example |
| One or two steps, one of each kind, the test always first | 1 to 4 rounds of any kind, in the order you send |
| Questions of a removed step were kept | They are removed with the round |
| Publishing approved the interview questions | Each round is approved, and each job finalised, before publishing |
| `missing[].step`: 3 values | 2 more: `rounds` and `review` |
| `setup_step`: 0 to 3 | 0 to 4: job, skills, rounds, content, final review |
| `PUT /campaigns/{campaign_id}/test-questions/order` took every test question of the job | Every question of one test |

New fields: `name`, `reason`, `skill_ids`, `topics` and `approved_at` on `steps`; `topics` and `proof` on skills; `finalised_at` on `setup.jobs[]`.

Campaigns that are already published count as approved and finalised. Open drafts keep their steps and questions, but each round must be approved and each job finalised before publishing.
