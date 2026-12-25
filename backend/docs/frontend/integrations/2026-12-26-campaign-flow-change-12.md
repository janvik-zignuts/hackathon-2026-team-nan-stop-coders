# Campaign flow: change 12, setting up a group discussion

- **Date:** 2026-12-26
- **Status:** implemented on `feat/run-all-rounds`; not merged or deployed; static checks only, not run
- **Changes:** [change 11](2026-12-26-campaign-flow-change-11.md)
- **Before use:** `alembic upgrade head`, then restart the API and the worker
- **Environment variables:** none new

HR can add a `group_discussion` round to a job, fill it in and approve it. **Candidates cannot take it yet.** A job with this round can be finalised, but not published. Paths start with `/api/v1`.

## APIs

| API | Permission | Change |
|---|---|---|
| `PUT /campaigns/{campaign_id}/steps` | `campaigns.update` | Accepts the kind `group_discussion` |
| `PUT /rounds/{step_id}/content` | `campaigns.update` | Accepts the content below |
| `GET /discussion-topics` (`list_topics_for_round`) | `campaigns.update` | New. Topics that all organisations share. Filters: `field`, `level`, `search`, `page`, `page_size` |
| `GET /round-requests/{job_id}` | `campaigns.update` | The option can have the kind `group_discussion` |

The other APIs of a round work as before: AI writes the content, a person changes and approves it.

```json
{
  "updated_at": "2026-12-26T10:00:00Z",
  "content": {
    "kind": "group_discussion",
    "topic": "Should a shop spend more on ads or on better service?",
    "background": "Sales of a small shop went down this year. Agree on one plan.",
    "min_people": 4,
    "max_people": 8,
    "criteria": [
      {"skill_id": "…", "text": "Answers what others said", "marks": 100}
    ]
  }
}
```

| Field | Rule |
|---|---|
| `topic` | 1 to 500 characters |
| `background` | 1 to 5000 characters. Everyone reads it first |
| `min_people`, `max_people` | 3 to 12, and the largest is not below the smallest. 4 and 8 when left out |
| `criteria` | At most 10 lines. All marks make 100 to approve it. Each person gets their own marks |

The length of the discussion is `minutes` of the round. Errors are the same as for a work task: 409 when someone else saved first or the job is locked, 422 with the field.

## Frontend actions

- Add `group_discussion` to the kinds and stages, with the label "Group discussion".
- Build the form for the content. "Choose a topic" loads `GET /discussion-topics`: copy `title` and `description` into `topic` and `background`. `description` can be empty, and then HR writes the background.
- Show a notice when `can_run` of the round is false. `publish_problems` has the text: "Group discussion is not available for candidates yet".
- New next step codes of the candidate, for later: `discussion_next` and `discussion_in_progress`. The texts come from the API.

## Known limits

- AI does not add a group discussion to its own plan until candidates can take it. HR can add one, or ask for it in their own words.
- Groups, times and the discussion itself are not part of this change.
