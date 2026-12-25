# Voice interviews

Status: implemented on `feat/interview-engine`, **not run**: no call, migration, recording or paid request was made. Limits below come from the code.

## One engine for everyone

A voice interview is a way to do an attempt (`attempt.mode = voice`), next to the written one. People from a campaign and people added without a campaign use the same invitation, room, agent and evaluation.

| | In a campaign | Without a campaign |
|---|---|---|
| When | The interview time the team offered | `starts_at` and `ends_at` of the invitation |
| Length | Minutes of the interview step | `minutes`, 5 to 90 |
| Link | The team copies the link or the code | The same |
| Marks | From the campaign's own rules | None; only the assessment |

## From invitation to result

1. **Invitation.** Creates a link and a code of 6 characters. Only hashes are stored. Both are derived from the invitation's ID and `SECRET_KEY`, so people with `candidates.update` can read them again while the invitation is usable. After a change of `SECRET_KEY`, or for an invitation made before this, they cannot be shown again. A new invitation ends the earlier one.
2. **Consent.** Nothing starts and nothing is recorded before the candidate agreed to the current notice. A setting that changes later never records more than they agreed to.
3. **Join.** Creates the session, builds and checks the plan, uses a credit and sends one agent to the LiveKit room.
4. **Call.** The agent claims the session and saves everything as [records](../../verviq-live-interview-contract.md).
5. **End.** The answers are handed in and a job writes the assessment. A person decides.

A call can begin with a [group discussion with AI participants](group-discussions.md), which has [its own score](group-discussion-scores.md). The interview after it does not change.

## Who decides what

Python runs the interview; the language model reads a reply and proposes. The orchestrator checks each proposal:

- **Next question:** required questions first, then the skill that was just mentioned, then the interviewer who asked least. Nobody asks more than two main questions in a row.
- **Follow-up:** must be a real question, about a known skill, not a repeat and not about a private matter. Otherwise the follow-up a person approved is used, or the next question.
- **Required questions** are asked word for word.
- **Hints:** 2 per interview and 1 per question, counted in the saved state.
- **Other language:** asks once for English, keeps the original text and leaves a note. An uncertain case is never a violation.
- **Out of time:** goes to the closing part.

## The plan of a campaign interview

`interview_plans/service.py` builds it once, at the first join. Later changes never reach a running interview.

| Part | Where it comes from |
|---|---|
| Rounds of the call | One for each section in `interview_setup`, in the order HR chose. A section without questions is left out |
| Interviewer | The role of the section. Name, voice, tone and strictness of the section win over the standard of the role; `focus` is added to the instructions |
| Time | `minutes` of each section, or a share by its questions, fitted to the time before the closing part |
| Questions | The same as in the written interview: all must-ask questions, one about the candidate's own test answer, and those about the resume. Only the last ones are optional |
| Questions of the invitation | Asked too, in the section of their role, or else in the expert's section |
| Follow-ups | 0 or 1 for each question (`max_follow_ups`) |
| Extra question | `extra_question_skill`. The agent makes up one question about it at the end of the section, also when other questions were about that skill. Only when at least 60 seconds of the section are left, and never at the cost of a must-ask question |

Without a campaign there are no sections: one panel of three interviewers asks about the job's skills. There, the agent makes up questions only about skills that no question touched yet.

**Must-ask questions and time.** They are asked even after the time of a section is over. The agent keeps 90 seconds free for each one that waits (`must_ask_reserve_s`): with less, follow-ups and optional questions are skipped. Only the total time stops them. A must-ask question that was never asked leaves the round without a score; it is never a zero.

**Questions about the resume.**

- `prepare_resume_questions` starts when the interview time is set, and when a resume arrives after that. The number follows the mix that HR approved.
- Name, contact details and personal lines are removed before AI reads the resume. Each question needs a skill of the round and a quote that is really in the resume. `interviews/utils.is_personal` refuses personal topics, also when a person edits.
- They are saved in `candidate_question`. HR can change or remove them until the first try starts. Without a readable resume, only the must-ask questions are asked.

## When something breaks

| Problem | What happens |
|---|---|
| Candidate loses the connection | The clock stops. The agent waits 180 s, then the team decides |
| Agent process stops | Its lease ends after 30 s. The worker sends another agent, which goes on from the last checkpoint. After 6 agents or 10 minutes the team decides |
| API not reachable | Records wait in a file and are sent in order later |
| Speech or model fails | Tried again, then the planned question is used |
| Nobody joins | Marked as a no-show when the time is over |
| Candidate's data is deleted during the call | The call and its recording stop, and the file is deleted |
| Recording fails | The interview goes on; the recording shows as failed |
| No recording was made | The interview goes on; the reason is saved and shown |

## Jobs and regular work

The existing worker (`python -m scripts.worker`) runs all of it. Jobs do not use Redis; only [camera checks](proctoring.md) do. They are rows in `background_job`, with one unfinished job for each piece of work, 3 tries and a time limit of 5 minutes.

| Job | Work |
|---|---|
| `evaluate_interview` | Assessment with evidence, missing points and limits |
| `evaluate_discussion` | [Score of the group discussion](group-discussion-scores.md) |
| `stop_recording` | Ends the recording at the provider |
| `process_recording` | FFmpeg, private upload, deletes the original. The last try keeps the original, so it can always be played |
| `analyse_speakers` | Optional second-voice note |
| `upload_evidence` | Pictures of [camera checks](proctoring.md) |
| Regular | Stale sessions, no-shows, recordings without news, expired recordings and pictures, late interviewers after a scan, silent viewers |

## Run it

Four processes, each deployed alone. [Camera checks](proctoring.md) need a fifth, see the README:

```bash
alembic upgrade head
```

```bash
uvicorn src.main:app
```

```bash
python -m scripts.worker
```

```bash
python -m voice_agent.main start
```

The agent has its own packages (`requirements-agent.txt`) and image (`voice_agent/Dockerfile`). `scripts/deploy_agent.sh` sends it to LiveKit Cloud.

Set up once:

1. Put the variables of the voice section in `.env.example` into each process. `INTERNAL_SERVICE_TOKEN` must be the same in the API and the agent.
2. In LiveKit, add the webhook `<backend>/api/v1/livekit/webhooks` with the same API key.
3. For recordings: B2 must be configured, `RECORDING_ENABLED=true`, and FFmpeg installed for the worker (it is in the Docker image).
4. If both `OPEN_AI_API_KEY` and `OPEN_AI_KEY` are set, `OPEN_AI_API_KEY` wins. Keep one.

**The agent's disk.** `RECORDER_DIR` should be on a disk that survives a restart. LiveKit Cloud has none, so there an agent that dies while the API is also down can lose the last unsent records.

**Migration.** `b7d4e1f9a2c6` adds 8 tables and optional columns. It deletes nothing.

## Not possible today

- **Cloudinary:** not used. The project already stores files privately in Backblaze B2, and LiveKit writes there directly.
- **Pausing a recording:** LiveKit Egress cannot. The page says that the recording goes on.
- **Noticing a second voice during the call:** Deepgram Flux does not separate speakers. The check runs after the interview, on the recording.
- **Recognising other spoken languages reliably:** the speech model only knows English, so other languages often arrive as odd English words.
- **Running a candidate's code:** it is only read.
