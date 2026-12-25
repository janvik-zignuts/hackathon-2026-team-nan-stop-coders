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

1. **Invitation.** Creates a link and a code of 6 characters. Only hashes are stored. A new invitation ends the earlier one.
2. **Consent.** Nothing starts and nothing is recorded before the candidate agreed to the current notice. A setting that changes later never records more than they agreed to.
3. **Join.** Creates the session, builds and checks the plan, uses a credit and sends one agent to the LiveKit room.
4. **Call.** The agent claims the session and saves everything as [records](../../verviq-live-interview-contract.md).
5. **End.** The answers are handed in and a job writes the assessment. A person decides.

## Who decides what

Python runs the interview; the language model reads a reply and proposes. The orchestrator checks each proposal:

- **Next question:** required questions first, then the skill that was just mentioned, then the interviewer who asked least. Nobody asks more than two main questions in a row.
- **Follow-up:** must be a real question, about a known skill, not a repeat and not about a private matter. Otherwise the follow-up a person approved is used, or the next question.
- **Required questions** are asked word for word.
- **Hints:** 2 per interview and 1 per question, counted in the saved state.
- **Other language:** asks once for English, keeps the original text and leaves a note. An uncertain case is never a violation.
- **Out of time:** goes to the closing part.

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

## Jobs and regular work

The existing worker (`python -m scripts.worker`) runs all of it. No Redis is used: jobs are rows in `background_job`, with one unfinished job for each piece of work, 3 tries and a time limit of 5 minutes.

| Job | Work |
|---|---|
| `evaluate_interview` | Assessment with evidence, missing points and limits |
| `stop_recording` | Ends the recording at the provider |
| `process_recording` | FFmpeg, private upload, deletes the original. The last try keeps the original, so it can always be played |
| `analyse_speakers` | Optional second-voice note |
| Regular | Stale sessions, no-shows, recordings without news, expired recordings |

## Run it

Four processes, each deployed alone:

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
