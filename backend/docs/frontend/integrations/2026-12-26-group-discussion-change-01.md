# Group discussion: change 01, a round of its own

- **Date:** 2026-12-26
- **Status:** implemented on `feat/ai-group-discussion-round`; not merged or deployed
- **Verification:** static review only
- **Changes:** [initial note](2026-12-26-group-discussion-initial.md). Its parts about the setup inside an AI interview no longer apply

A group discussion is now a separate round: **one candidate with 2 to 5 AI people** and an optional AI moderator. Other candidates are never in it. An AI interview has only its interviewers.

## Before and after

| Where | Before | Now |
|---|---|---|
| Round of the kind `group_discussion` | Finalising a job gave 409 "not available for candidates yet" | Works like every other round |
| `PUT /rounds/{step_id}/content`, `kind: group_discussion` | `topic`, `background`, `min_people`, `max_people`, `criteria` | The setup below. **Breaking.** Older saved rounds are read as `topic` and `brief` |
| `PUT /rounds/{step_id}/interview-setup` | `group_discussion` | **Removed.** Ignored when it is still sent |
| `POST /applications/{id}/voice-invitation`, `group_discussion` | `choice`, `setup`, `topic_id`, `topic`, `brief` | Only `topic_id`, or `topic` with `brief`. `choice` and `setup` are ignored |
| `GET /candidate/me`, `next_step.code` | `discussion_next` | `discussion_not_open`, `discussion_open`, `discussion_time_passed`, `discussion_in_progress`, `discussion_stopped` |
| `GET /discussion-voices`, `defaults` | Also side, personality and more | Without the removed fields |
| `GET /discussion-rubric` | `round_weight`, `max_round_weight` | **Removed.** The weight of the round is used |

**Removed settings:** the side of each person and of the candidate, `personality`, `verbosity`, `interrupt_tendency`, `knowledge`, `target_share_min`, `target_share_max`, `allow_one_sided`, `round_weight`, `minutes`. Verviq always has people for and against the topic.

## Setting up the round

`PUT /api/v1/rounds/{step_id}/content`, operation `save_round_content`, needs `campaigns.update`.

The round's own `minutes` are the length: **5 to 20**. Anything else is in `problems` and blocks the approval.

```json
{
  "updated_at": "2026-12-26T10:00:00Z",
  "content": {
    "kind": "group_discussion",
    "topic_source": "fixed",
    "topic": "Should remote work be the default for tech companies?",
    "brief": "A company of 200 people has to decide this month.",
    "category": "business",
    "format": "free_flow",
    "conclusion": "candidate_summarises",
    "moderator": {"name": "", "voice": "", "tone": "neutral"},
    "participants": [
      {"name": "Riya", "voice": "riya", "tone": null, "instructions": ""},
      {"name": "Cole", "voice": "cole", "tone": null, "instructions": ""}
    ]
  }
}
```

| Field | Rules |
|---|---|
| `topic_source` | `fixed`: send `topic`. `bank`: send `topic_id` from `GET /discussion-topics`. `choose_at_plan` (standard): HR chooses for each candidate |
| `participants` | 2 to 5 people, or empty: then `participant_count` (2 to 5, standard 3) standard people |
| `voice` | A code from `GET /discussion-voices`. It decides accent and gender. Empty: a standard voice |
| `moderator` | `null`: no moderator |
| `invite_after_seconds` | 15 to 180, standard 45: when a quiet candidate is invited to speak |
| `may_interrupt_candidate`, `interrupt_candidate_after_seconds` | Standard on, 60 (30 to 300) |
| `competency_weights` | `null`, or all 8 competencies with a total of 100 |

Two people cannot have the same name or voice (422). An unknown `topic_id` gives 422. Start the form with `defaults` of `GET /discussion-voices`. AI can write a topic with the same endpoints as for a work task.

With `choose_at_plan`, `warnings` of the round says that every candidate needs a topic. Until then they cannot start. Choose it with `POST /applications/{id}/voice-invitation`:

```json
{"group_discussion": {"topic_id": "550e8400-e29b-41d4-a716-446655440000"}}
```

409 `data.reason`: `topic_needed`, `topic_not_found`, `only_a_topic` (questions were sent), `discussion_not_possible` (`place: in_person`), `not_a_discussion` (a topic was sent for an AI interview).

## Moving a candidate in

Same as for an AI interview: send `window` with the decision or later with `PUT /applications/{id}/interview-window`. The candidate gets an email that says they discuss with AI participants.

## Candidate

1. For `discussion_open` and `discussion_in_progress`, call `POST /candidate/voice-interview/open`, then `GET /candidate/voice-interview`, exactly as for a voice interview.
2. `interviewers` is empty and `group_discussion` holds the topic, the people and the minutes. Do not show interviewer text.
3. `POST /candidate/steps/{step_id}/attempts` never starts a discussion: 409. There is no written form.
4. The call ends when the discussion ends. Camera and voice are recorded, as in an interview.

A candidate who only uses text cannot take this round: `next_step.code` is `nothing_to_do`. HR leaves the round out for them.

## Report

- The score of the round is the mark of the discussion. `parts` stays null. Details: `GET /voice-interviews/{session_id}/discussion-evaluation`, where `round.weight` is 100.
- With `PUT .../discussion-evaluation/counting` and `is_counted: false`, the round is not needed for the total.
- Too little said gives no score. HR can take it out of the score, give a second try or leave the round out.
- The answer assessment (`.../evaluation`) does not exist for this call: asking for it gives 409 `no_answers`.
- Interviews that were already held with a discussion inside keep their score and `parts`.

## Known limits

- A discussion inside an AI interview that is set up but not held yet is no longer used. Add a separate round instead.
- No live call was made with this change.
