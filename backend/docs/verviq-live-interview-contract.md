# Verviq AI: live interview contract (shared by voice agent, backend and frontend)

**Current version: 2**

## Changelog

**Version 2 (2026-12-25)**

- `contract_version` is now `2`. The agent and the backend refuse plans with any other version.
- Scoring polls for ended interviews. `complete` no longer starts a scoring job.
- Table names are singular, and the organisation column of `interview` is `organisation_id`.
- The silence prompts in the example are `[12, 30]`, before `[8, 20]`.
- The `end_reason` values are fixed, including the new `candidate_ended`, and each one has a `status`.
- `latency_summary` has a fixed shape.
- `answer_text` is `null` while a question has no answer, never an empty string.
- `failed` now means only a system error. `candidate_left`, `candidate_paused` and `abusive` are `completed`.
- New: how scoring treats interviews that ended early (section 2, Scoring).
- New: the candidate can end the interview with a message from the page (section 4).
- Written down as already agreed: the service token header, the response wrapper, and the decision timeout of 1200 ms, before ~800 ms.

**Clarified on 2026-12-25, still version 2.** The live plan and the write-back did not change.

- Section 3 describes the new live call. It replaces the separate decision call and its 1200 ms timeout.
- The candidate can also end by voice ("let's end here"). The agent asks once to confirm. The result is the existing `candidate_ended`.
- Planned questions are spoken exactly as written.
- `silence_prompt_s`: the agent offers once per question to repeat it, after the first value. After the second value it moves on. It no longer rephrases the question in between.
- The `detail` of guardrail events is now usually empty. `category` says what happened.
- The table of asked questions is now called `voice_question`, because `interview_question` already holds the questions that HR approves. Requests did not change.

**Version 1:** first version.

This is the agreement between the **backend** (templates, plan builder, storage) and the **voice agent** (live interview). Both sides build against this document, so they can be developed in parallel. Change it only by agreement, and version it (`contract_version`).

## 1. Live plan (backend → agent)

The backend produces this **once per interview**, from the template snapshot + candidate resume + JD (layer 2, before the call). The agent only ever reads this.

**Never include**: expected points / answer keys, rubrics, scores, skill weights, `reason` text written for HR, candidate email or other personal data beyond the first name.

```json
{
  "contract_version": 2,
  "interview_id": "uuid",
  "mode": "practice | hiring",
  "language": "en",
  "candidate": { "first_name": "Rahul" },
  "company_blurb": "Optional 2–3 sentences HR wrote, used to answer 'Any questions for us?'",
  "settings": {
    "total_duration_s": 1800,
    "answer_time_limit_s": 150,
    "silence_prompt_s": [12, 30],
    "hint_policy": "none | rephrase | one_nudge"
  },
  "agents": [
    {
      "agent_id": "uuid",
      "role_type": "hr | technical | manager | culture | domain_expert",
      "display_name": "Ananya",
      "voice": "flux-...-en",
      "tone": "friendly | neutral | formal",
      "strictness": "low | medium | high",
      "focus_skills": ["communication"],
      "instructions": "Extra persona instructions from the template (no answer content)."
    }
  ],
  "rounds": [
    {
      "round_id": "uuid",
      "ord": 1,
      "name": "Technical deep-dive",
      "type": "conversation | coding",
      "lead_agent_id": "uuid",
      "panel_agent_ids": ["uuid"],
      "duration_s": 600,
      "target_questions": 5,
      "max_followups": 2,
      "items": [
        {
          "plan_item_id": "uuid",
          "ord": 1,
          "source": "bank | resume | jd",
          "text": "You built a dashboard with Redux at X. Why Redux over Context there?",
          "skill": "state management",
          "difficulty": "easy | medium | hard",
          "is_mandatory": true,
          "time_limit_s": 180
        }
      ],
      "probe_topics": ["testing (not shown in resume)", "claimed 40% perf gain at X"]
    }
  ]
}
```

Rules: rounds sorted by `ord`; 1–5 agents; every `lead_agent_id` and `panel_agent_ids` entry exists in `agents`; `coding` rounds are skipped by the voice agent until the E2B module exists.

## 2. Write-back (agent → backend, internal API, service token)

Every request sends `Authorization: Bearer <INTERNAL_SERVICE_TOKEN>`. Every response has the shared wrapper `{status_code, message, data}`; the live plan is in `data`.

All writes are **asynchronous** from the agent's side (never block speech) and **idempotent**: the agent generates the UUIDs, so a retry never creates duplicates.

| Method & path | Body | Purpose |
|---|---|---|
| `GET /internal/interviews/{id}/live-plan` | — | Returns the live plan above; marks the interview `live` |
| `POST /internal/interviews/{id}/questions` | `{question_id, round_id, agent_id, plan_item_id?, parent_question_id?, source: bank\|resume\|jd\|follow_up\|probe, text, skill?, difficulty?, asked_at}` | `ask()`: every question, including live follow-ups and probes |
| `PATCH /internal/interviews/{id}/questions/{question_id}/answer` | `{answer_text, answered_at}` | Links the candidate's answer to the question. Can be sent again with a longer text; the newest `answered_at` wins |
| `PATCH /internal/interviews/{id}/plan-items/{plan_item_id}` | `{status: asked\|skipped}` | Plan progress |
| `POST /internal/interviews/{id}/turns` | `[{turn_id, seq, speaker: candidate\|agent, agent_id?, text, interrupted, started_at, ended_at}]` | Raw full transcript (includes guardrail replies, small talk) |
| `POST /internal/interviews/{id}/events` | `{event_id, type: guardrail\|system, category, detail, at}` | Guardrail and system events |
| `POST /internal/interviews/{id}/complete` | `{status: completed\|failed, end_reason, ended_at, latency_summary}` | Ends the interview. The first result stays |

`voice_question` (structured Q&A, used for scoring) and `transcript_turn` (everything that was said) are both kept.

**Unanswered questions:** the agent sends no answer, so `answer_text` and `answered_at` stay `null`. They are never empty strings.

### How an interview ends

| `end_reason` | `status` | When |
|---|---|---|
| `completed` | `completed` | All rounds are done, also when the candidate presses End in the closing round |
| `time_up` | `completed` | The total time ran out before all rounds were done |
| `candidate_ended` | `completed` | The candidate pressed End before the closing round, or asked by voice to end and confirmed it |
| `candidate_paused` | `completed` | The candidate asked to continue another day |
| `candidate_left` | `completed` | The connection was lost, and the candidate did not come back within 60 seconds |
| `abusive` | `completed` | Ended after a second abusive message |
| `error` | `failed` | A technical problem, or a plan that is not valid |

`failed` means a system error and nothing else. What the candidate did is always `completed`, so it is scored, and `end_reason` says how the interview ended.

`latency_summary` measures from the end of the candidate's turn to the first sound of the agent. All values are whole numbers, and `0` when there were no turns:

```json
{"turns": 24, "avg_ms": 1350, "p95_ms": 2100, "max_ms": 2600, "decision_timeouts": 1}
```

`decision_timeouts` counts the replies where the live call was too late and the local check was used.

### Tables

| Table | Content |
|---|---|
| `interview` | One row for each interview: `organisation_id`, `status`, `live_plan`, `started_at`, `ended_at`, `end_reason`, `latency_summary`, and the plan builder's columns |
| `interview_plan_item` | Progress of each planned question: `pending`, `asked` or `skipped` |
| `voice_question` | Every question with its answer |
| `transcript_turn` | Everything that was said |
| `interview_event` | Guardrail and system events |

### Scoring

This part is for interviews without an `attempt_id`. A candidate's interview round is marked by the campaign flow as soon as it is submitted, see [voice-interview.md](backend/logic/voice-interview.md).

Scoring **polls** `interview` for rows with `status = 'completed'` that it has not scored yet. Nothing notifies it. With every `end_reason` except `completed`, some questions may never have been asked or answered.

**Interviews that ended early (note for layer 4).** They have the status `completed`, so they are scored. The report must make clear that they are incomplete:

- Show how the interview ended and "X of Y questions answered". For `candidate_ended`: "Ended early by candidate: X of Y questions answered". Give `time_up`, `candidate_left`, `candidate_paused` and `abusive` their own wording.
- Score only the questions that were answered. An unanswered question is not a zero.
- List the must-have skills that were not reached.
- If fewer than 40% of the mandatory questions were answered, show "Insufficient data" instead of an overall recommendation.

Where to find this:

- **X, answered:** rows of `voice_question` that have a `plan_item_id` and whose `answer_text` is not `null`. Follow-ups and probes have no `plan_item_id`, so they do not count.
- **Y, meant to be asked:** for each round in `interview.live_plan`, the smaller of `target_questions` and the number of `items`, added up. Leave out `coding` rounds, because they are skipped. Do not count every item of the plan: it can hold more than a round is meant to ask.
- **Mandatory:** `is_mandatory` of the items in `interview.live_plan`, matched by `plan_item_id`. `interview_plan_item` does not have this value.
- **Must-have skills:** not in the live plan, which has only one `skill` for each item. Take them from the template.

`end_reason` records what ended the interview first. If the time ran out and the candidate then presses End in the closing round, it stays `time_up`.

## 3. The live call (inside the agent, one per candidate reply)

One streamed, structured call does **guardrails**, **interview flow** and **wording**. The fields come in this order, so the orchestrator approves the decision before the first word is spoken:

```json
{
  "category": "answer | clarification | answer_request | cross_agent_request | manipulation | score_request | off_topic | abusive | distress",
  "addressed_agent_id": "uuid | null",
  "verdict": "complete | partial | vague | off_topic | none",
  "action": "next | follow_up | probe | policy",
  "skill": "string | null",
  "follow_up_text": "string | null",
  "say": "what to speak"
}
```

- With `next`, `say` is only a short acknowledgement. The agent then speaks the planned question exactly as it is in the live plan, so its text must sound natural when spoken.
- With `follow_up`, `say` holds the acknowledgement and the question.
- When the orchestrator refuses an action, for example because the follow-up limit is reached, `say` is thrown away.
- Obvious guardrail lines are recognised locally and answered with a fixed line, without the call.
- If the call is later than `TURN_TIMEOUT_MS` (2500 by default) or fails, the agent uses the local check, a fixed acknowledgement and the planned question.

The call receives the question, the reply, the skill, the next planned question and recent turns, **but no expected points**. Completeness is judged on whether the reply addressed the question with specifics, so no answer content can leak into speech. Scoring against expected points happens only after the interview.

## 4. Ending from the page (frontend → agent)

When the candidate presses End, the page publishes this LiveKit data message, in reliable mode:

```json
{"type": "end_interview"}
```

- The agent stops speaking, saves the answer it has already heard, says goodbye and completes the interview at once.
- Only messages from the candidate count. Repeated and unknown messages are ignored.
- The 60-second wait is only for connections that are lost without this message.
