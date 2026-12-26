# Live interview contract, version 4

- **Status:** version 3 is implemented on `feat/interview-engine`. Version 4 (group discussion) is on `BE/feat/gd-session`; not merged, deployed or run in a live call
- **Source of truth:** [`voice_agent/contract.py`](../voice_agent/contract.py). The API imports the same file, so both sides cannot differ
- **Accepted plans:** 3 and 4. Version 3 plans that were saved before still run. Version 2 plans are refused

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
| `POST …/microphone` `{epoch, present[], failed[], wanted}` | Only in person: move the microphone. `present` and `failed` are role types, `wanted` one or null | `{is_owner, role}`; `role` is null when no microphone is left |
| `POST …/records` `{epoch, records[]}` | Save up to 50 records | One outcome for each record |

**Ownership.** Every claim raises `epoch`. Records and heartbeats with an older epoch get `stale` or `is_owner: false`. That agent leaves at once, without closing the room.

**Records.** The agent makes every ID, so sending twice adds nothing. They are applied in order.

| `kind` | Holds |
|---|---|
| `question` | Text, interviewer, `origin`, `skill`, `parent_question_id`, `context_ref`, position |
| `answer` | Text so far, `status` (`answered`, `unanswered`), `channel` (`voice`, `chat`) |
| `turn` | One spoken line, with start, end and whether it was interrupted. `agent_id` is the interviewer or the AI participant; `interrupted_by` is `candidate` or the ID of who cut in. Optional: `round_id`, `phase` (`gd_opening`, `gd_discussion`, `gd_conclusion`, `interview`), `is_fixed_line` for a set phrase, and `longest_pause_ms` and `long_pauses` (2 s and more), empty when words had no times |
| `discussion_summary` | Once, at the end of a group discussion: speaking time and share per person, invitations, points. No marks |
| `discussion_ledger` | Before the summary: every point with `line_id` (the `record_id` of its turn), who answered which point, repeated points, turns off the topic. The backend scores from it |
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
| `settings.is_ai_led` | `false`. `true` in every new campaign interview |

`job.skills[].is_claimed` says whether the resume mentions a skill. When it is false, no interviewer says that the candidate claimed it.

### AI-led interview

With `settings.is_ai_led` the agent writes every main question during the call. An item of a round is then only a place for one, and its `text` is asked when none could be written. `rounds[].skills` says what the questions can be about, and `job.experience` (such as `5 to 8 years`) sets their level. The `question` record has `origin: dynamic` and one of these skills. Plans without the field run as before. An older agent refuses the new fields, so deploy the agent first.

### Group discussion (version 4)

`rounds` can begin with one round of `type: "group_discussion"`. `LivePlan.interview_part()` is the same plan without it and without its time; the interview runs on that part alone.

| Field | Rule |
|---|---|
| `topic`, `brief`, `category` | The final text. The agent never reads the topic bank |
| `duration_s` | 300 to 1200, part of `settings.total_duration_s` |
| `format`, `conclusion`, `candidate_stance` | `free_flow` or `structured`; `candidate_summarises`, `moderator_summarises` or `none`; `free`, `assigned_for` or `assigned_against` |
| `moderator` | Name, voice, tone; or null |
| `participants` | 2 to 5, each with name, voice, tone, stance, personality, verbosity, interrupt tendency, knowledge, instructions |
| `target_share_min`, `target_share_max`, `invite_after_s` | When the candidate is invited, and when others are heard |
| `may_interrupt_candidate`, `interrupt_candidate_after_s` | A polite way in after a long speech |

Refused: a second discussion, one that is not first, equal names or voices, no participant for or none against (unless `allow_one_sided`), and a discussion in a version 3 plan.

### In person

`place` is `virtual` (also when it is missing) or `in_person`. Then each role type occurs once, and a group discussion is refused. The version stays 4, but an older agent refuses the unknown field, so deploy the agent first.

The agent waits for people before it reads the plan. So the job metadata holds `{"interview_id", "stations": ["hr", "domain_expert", "manager"]}` for an interview in person.

## 3. In the room

### Participant attributes of the agent: the state now

| Attribute | Value |
|---|---|
| `verviq.agent_id`, `verviq.display_name`, `verviq.role_type` | Who leads the conversation |
| `lk.agent.state` | `listening`, `thinking`, `speaking` (set by LiveKit) |
| `verviq.recording` | The provider's state. Show "Recording" only for `active` |
| `verviq.ended` | End reason, once |
| `verviq.error` | A safe sentence for the candidate |
| `verviq.stage` | Only in a call with a group discussion: `discussion`, then `interview` |
| `verviq.gd.phase` | `opening`, `opening_statements`, `discussion`, `conclusion` |
| `verviq.gd.topic` | The topic |
| `verviq.gd.speaker_id`, `verviq.gd.is_moderator` | Who speaks or spoke last. `verviq.agent_id` and `verviq.display_name` say the same person, `verviq.role_type` is `moderator` or `participant` |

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
| `candidate.speaking_while_muted` | `{}`. The page noticed a voice while the microphone is off. Only used in a group discussion |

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
| `discussion.state_changed` | `{phase, topic, brief, format, candidate_stance, duration_s, time_left_s, has_interview_next, participants[{participant_id, display_name, is_moderator, is_ai}]}`. Never who takes which side |
| `discussion.speaker_changed` | `{speaker_id, display_name, is_moderator}` |
| `discussion.candidate_invited` | `{speaker_id}`: someone asked the candidate to speak |
| `discussion.mute_reminder` | `{reason}`: `muted`, `no_microphone` |
| `discussion.completed` | `{has_finished, next}`: `next` is `interview` or `end` |

During a discussion, `interview.state_changed` has `phase: "discussion"` and `question: null`. `time_left_s` in it and in `interview.timer_sync` is that of the whole call; `discussion_time_left_s` is that of the discussion.

The agent accepts page messages only from the participant `candidate-{interview_id}`, checks each payload and drops repeated IDs. They are wishes: the agent decides.

### In person: the computers

Identity: `station-{interview_id}-{role_type}`. Only the server sets these attributes of a computer:

| Attribute | Value |
|---|---|
| `verviq.station_role` | Its role type |
| `verviq.plays` | Role types whose sound it plays, with commas. Empty while another computer speaks for it |
| `verviq.microphone` | `on` for the one live microphone, else `off` |
| `verviq.microphone_wanted` | `on` while the team waits for the microphone to move here |

- The agent listens only to the computer with `verviq.microphone: on`, and to nobody while an interviewer speaks and for 0.4 s after that.
- It accepts `candidate.ready`, chat and typing from every computer; pause, resume and end only from the one with the microphone. It ignores hidden pages.
- When a computer or the microphone track is missing, it stops at once, also in a sentence, and the clock stops. This uses no pause time. When all is back, it asks the open question again. After 10 minutes it ends with `error`.
- When the microphone track is missing for 10 s, it asks the API for the next one. A muted track is only a reminder.
- New event records: `station_disconnected`, `station_back` (`system`), `microphone_moved` (`control`).

### Differences from the names first proposed

| Proposed | Now | Why |
|---|---|---|
| `candidate.mute_changed`, `candidate.screen_share_changed` | LiveKit track state | It cannot be wrong or forged by a message |
| `interview.speaking_changed` | `lk.agent.state` | LiveKit already publishes it, and it reaches a page that joins late |
| `interview.caption` | Text stream `lk.transcription` | LiveKit's own captions, in step with the voice |
| `interview.reconnecting` | LiveKit connection state in the browser | A lost connection cannot carry a message |
| `interview.started`, `interview.progress_updated` | `state_changed`, `question_started` | The same information |

## 4. Changes from version 3 to version 4

- New: the group discussion round, `interrupted_by`, the records `discussion_summary` and `discussion_ledger`, the optional fields of `turn` above, the event type `discussion` (`phase_change`, `time_warning`, `candidate_invited`, `candidate_unresponsive`, `candidate_muted_when_invited`, `cut_in`, `off_topic_redirect`), the attributes `verviq.stage` and `verviq.gd.*`, five messages from the agent and one from the page.
- Nothing was removed or renamed. A page for version 3 still works: it ignores the new messages and shows the right name.

## 5. Changes from version 2

- `claim`, `heartbeat`, `recording` and checkpoints are new. The plan is no longer fetched alone.
- Plan: `job`, `settings.silence`, `settings.hints`, `closing_s`, `max_pause_s`, `max_dynamic_questions`, `language_retries`, `recording`, `next_steps`; items have `kind` and `agent_id`.
- Removed: item status records, `silence_prompt_s`, hint policy names.
- The page may publish camera, screen and data, not only the microphone.
