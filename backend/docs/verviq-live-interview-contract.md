# Live interview contract, version 3

- **Status:** implemented on `feat/interview-engine`; not merged, deployed or run
- **Source of truth:** [`voice_agent/contract.py`](../voice_agent/contract.py). The API imports the same file, so both sides cannot differ
- **Replaces:** version 2 of `feat/voice-agent`. Version 2 plans are refused

Three parties talk to each other:

| From | To | How |
|---|---|---|
| Voice agent | API | HTTP, `/api/v1/internal/interviews/{id}/…`, header `Authorization: Bearer <INTERNAL_SERVICE_TOKEN>` |
| Candidate's page | API | HTTP with the interview cookie, see the [integration note](frontend/integrations/2026-12-25-voice-interview-initial.md) |
| Candidate's page | Voice agent | LiveKit room: audio, video, participant attributes, data messages |

The agent never touches the database. It never receives expected answers, scoring rules or notes of the hiring team.

## 1. Agent and API

| Call | Purpose | Answer |
|---|---|---|
| `POST …/claim` `{worker_id}` | Take the interview | `{epoch, lease_s, plan, checkpoint, recording}`; 409 when another agent has it or it is over |
| `POST …/heartbeat` `{epoch, candidate_present}` | Keep it, three times per lease (30 s) | `{is_owner, recording}` |
| `POST …/recording` | Start the recording, when consent and settings allow it | The recording state |
| `POST …/records` `{epoch, records[]}` | Save up to 50 records | One outcome for each record |

**Ownership.** Every claim raises `epoch`. Records and heartbeats with an older epoch get `stale` or `is_owner: false`. That agent leaves at once, without closing the room.

**Records.** The agent makes every ID, so sending twice adds nothing. They are applied in order.

| `kind` | Holds |
|---|---|
| `question` | Text, interviewer, `origin`, `skill`, `parent_question_id`, `context_ref`, position |
| `answer` | Text so far, `status` (`answered`, `unanswered`), `channel` (`voice`, `chat`) |
| `turn` | One spoken line, with start, end and whether it was interrupted |
| `chat` | A chat message; `record_id` is the message ID in the room |
| `event` | Something worth keeping, such as a mute, a hint or another language |
| `error` | A technical problem without the text of the exception; only Verviq's own staff can read it |
| `checkpoint` | The state to go on from |
| `complete` | End reason and latency summary; ends the session |

Outcomes: `saved` (also when it was there before), `retry` (something it needs is missing), `refused` (never send again), `stale` (another agent owns it).

`origin` of a question: `predefined`, `dynamic`, `follow_up`, `clarification`, `verification`.

`end_reason`: `completed`, `time_up`, `abusive` and `candidate_ended` hand the answers in. `candidate_left`, `candidate_paused`, `pause_limit`, `no_show` and `error` leave the decision to the hiring team.

## 2. The plan

`claim` returns a plan that was built and checked once, when the candidate first joined. It does not change after that. Defaults that matter:

| Setting | Default |
|---|---|
| `settings.silence` | 15 s "take your time", 45 s offer to repeat, 90 s offer time, 120 s offer a hint or to skip, 180 s move on |
| `settings.hints` | 2 per interview, 1 per question |
| `settings.max_pause_s` | 600 |
| `settings.closing_s` | 60 to 180, a tenth of the interview |
| `settings.max_dynamic_questions` | 3 |
| `settings.language_retries` | 1 |

`job.skills[].is_claimed` says whether the resume mentions a skill. When it is false, no interviewer says that the candidate claimed it.

## 3. In the room

### Participant attributes of the agent: the state now

| Attribute | Value |
|---|---|
| `verviq.agent_id`, `verviq.display_name`, `verviq.role_type` | Who leads the conversation |
| `lk.agent.state` | `listening`, `thinking`, `speaking` (set by LiveKit) |
| `verviq.recording` | The provider's state. Show "Recording" only for `active` |
| `verviq.ended` | End reason, once |
| `verviq.error` | A safe sentence for the candidate |

### Messages: topic `verviq.events`, reliable

```json
{
  "v": 1,
  "id": "5a0c…",
  "interview_id": "9b1e…",
  "type": "interview.question_started",
  "sender": "agent",
  "at": "2026-12-25T10:00:00Z",
  "seq": 12,
  "payload": {}
}
```

`seq` rises for each message of one agent process and starts again with the next process. Unknown types must be ignored. A message holds at most about 14,000 bytes.

| From the page | Payload |
|---|---|
| `candidate.ready` | `{}`. Ask for the whole state, after joining and after a reconnect |
| `candidate.chat_message` | `{text, is_code, question_id}`. Repeat with the same `id` until it is confirmed. `question_id` is the question on the page, so a late message does not answer the next one |
| `candidate.typing_changed` | `{is_typing}`. Counts for 10 s |
| `candidate.visibility_changed` | `{is_visible}`. Hidden for 5 s without sharing pauses the interview |
| `candidate.pause_requested`, `candidate.resume_requested`, `candidate.end_requested` | `{}` |

| From the agent | Payload |
|---|---|
| `interview.state_changed` | `{phase, agent_id, display_name, role_type, question, is_recording, time_left_s, is_paused, pause_left_s}` |
| `interview.question_started` | `{question_id, number, agent_id, text, is_practical}`. There is no total: follow-ups change it |
| `interview.question_completed` | `{question_id, status}` |
| `interview.agent_changed` | `{agent_id, display_name, role_type}` |
| `interview.chat_message` | `{message_id, agent_id, question_id, text, is_code}` |
| `interview.chat_received` | `{message_id}` |
| `interview.timer_sync` | `{time_left_s, is_paused, pause_left_s}`, every 10 s |
| `interview.recording_changed` | `{state}` |
| `interview.paused`, `interview.resumed` | `{reason, left_s}`, `{left_s}` |
| `interview.warning` | `{code, message_id?}`: `chat_limit`, `no_pause_left` |
| `interview.completed`, `interview.error` | `{reason}`, `{message}` |

The agent accepts page messages only from the participant `candidate-{interview_id}`, checks each payload and drops repeated IDs. They are wishes: the agent decides.

### Differences from the names first proposed

| Proposed | Now | Why |
|---|---|---|
| `candidate.mute_changed`, `candidate.screen_share_changed` | LiveKit track state | It cannot be wrong or forged by a message |
| `interview.speaking_changed` | `lk.agent.state` | LiveKit already publishes it, and it reaches a page that joins late |
| `interview.caption` | Text stream `lk.transcription` | LiveKit's own captions, in step with the voice |
| `interview.reconnecting` | LiveKit connection state in the browser | A lost connection cannot carry a message |
| `interview.started`, `interview.progress_updated` | `state_changed`, `question_started` | The same information |

## 4. Changes from version 2

- `claim`, `heartbeat`, `recording` and checkpoints are new. The plan is no longer fetched alone.
- Plan: `job`, `settings.silence`, `settings.hints`, `closing_s`, `max_pause_s`, `max_dynamic_questions`, `language_retries`, `recording`, `next_steps`; items have `kind` and `agent_id`.
- Removed: item status records, `silence_prompt_s`, hint policy names.
- The page may publish camera, screen and data, not only the microphone.
