# Voice interview of a candidate

There is one interview round. A candidate speaks it with the AI interviewers, or types it as a backup. Both use the same approved questions, time limit, credit, marks and report.

- **`src/interviews`** owns the round: which questions, in which order, and the saved turns (`interview_turn`).
- **`src/voice_interviews`** owns the call: the live plan, the transcript and the events.
- **`voice_agent/`** speaks. It knows only the [contract](../../verviq-live-interview-contract.md), and never opens the database.

## Flow

1. The candidate starts the round as before. This checks the interview time, the notices and the credit.
2. `POST /candidate/attempts/{attempt_id}/voice-session` creates an `interview` row for the attempt and calls the agent.
3. The agent asks for the live plan. It is built at that moment from the questions that are still open, so a new agent goes on where a lost one stopped.
4. Each question and answer is saved in `voice_question`, and copied to `interview_turn`. Only `interview_turn` is marked.
5. When the call ends, the round is submitted and `mark_attempt` starts.

## The live plan

| Part | Where it comes from |
|---|---|
| Questions | The same as in the typed interview: the part of each interviewer in the chosen order. All must-ask questions, one about the candidate's own test answer, and those about the resume. Only the last ones are not mandatory |
| Interviewers | The roles in `interview_setup` of the round, with the first published AI interviewer of each role, in English. Without one, the starter names |
| Time | `minutes` of each section, or a share by its questions, fitted to what is left of the attempt |
| Follow-ups | 0 or 1 for each question (`max_follow_ups`), because each answer is marked together with one follow-up |
| Name, voice, tone, strictness | From the section. Empty values: the standard of the role. Only voices that someone has heard in a call can be chosen (`InterviewerVoice`) |
| Extra question | `extra_question_skill`: the agent makes up one when time is left. It is saved as a turn without `question_id`, and marked like the others |

The points a good answer covers and the prepared follow-up are never sent. The agent writes its own follow-up from what the candidate said.

## Questions about the resume

- `prepare_resume_questions` starts when the interview time is set, and when a resume arrives after that. The number follows the mix that HR approved.
- Name, contact details and personal lines are removed before AI reads the resume. Each question needs a skill of the round and a quote that is really in the resume. `interviews/utils.is_personal` refuses personal topics, also when a person edits.
- They are saved in `candidate_question`. HR can change or remove them until the first try starts. Nobody has to approve them.
- Without a readable resume, only the must-ask questions are asked. When time gets short, must-ask questions come first.

## How a call ends

| `end_reason` | The round |
|---|---|
| `completed`, `candidate_ended`, `abusive` | Submitted |
| `time_up` | Submitted by time |
| `candidate_paused` | `needs_team`: a person decides about another day |
| `candidate_left`, `error` | Stays open. The usual 10 minutes to come back apply |

## Must-ask questions and time

The agent asks must-ask questions even after the time of a section is over (`voice_agent/orchestrator.py`). It keeps 90 seconds free for each one that waits: with less, follow-ups and optional questions are skipped. Only the total time stops it. A must-ask question that was never asked leaves the round without a score. It is never a zero.

## Recording

- Only when HR turned on `record_audio` **and** the candidate said yes (`attempt.recording_allowed`). The text and its version are in `interviews/constants.py`.
- `start_candidate_session` reserves the recording on the `interview` row, commits, and then starts it at LiveKit. LiveKit writes one sound file to our storage, with the interviewer on the left and the candidate on the right. A failure never stops the interview.
- The worker does two things every minute: `finish_recordings` saves whether the file is ready, and `remove_recordings` deletes files after the organisation's `retention_days` (90 without a setting), after a later "no", and when the candidate's data was deleted.
- The team gets a link for 2 hours. Opening a transcript or a recording is written in the history.

## Rules

- What arrives after the round was submitted, or after a switch to typing, stays in the call records only.
- A switch to typing continues with the next question. An answer that was typed is never replaced by speech.
- When the agent moves on after silence, the open question counts as skipped.
- Deleting a candidate's data removes the call records too, and the agent can save nothing more.
- The development route refuses the calls of real candidates.

## Known limits

- The agent speaks English only.
- The voice that is chosen for a platform AI interviewer (`warm`, `clear`, `calm`, `lively`) is not used. The voice of the section is.
- No call was recorded yet. The format and the storage settings follow the documentation of LiveKit.
- Nothing stops the agent at once when a candidate switches to typing. It leaves 60 seconds after they left the call.
