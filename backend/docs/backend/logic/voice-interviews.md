# Voice interviews

Status: implemented on `feat/interview-engine`, **not run**: no call, migration, recording or paid request was made. Limits below come from the code.

## One engine for everyone

A voice interview is a way to do an attempt (`attempt.mode = voice`), next to the written one. It always belongs to an interview round of a job.

| | |
|---|---|
| When | The interview time the team offered |
| Length | Minutes of the interview step, with approved extra time |
| Start | The candidate's personal page. No link is copied by hand; the link and the code still work |
| Recording | Camera and voice, always. Only voice at the company, or for a person with approved help without camera (`camera_off`) |
| In writing | Only a person with approved `text_only`. They get no invitation and nothing is recorded |

An interview without a round cannot be made or started any more. One that had already started can still be finished, and old results stay readable.

## From invitation to result

1. **Interview time.** Saving the time, one by one, in bulk or for a second try, also makes the invitation in the same transaction (`ensure_invitation`).
   - A new time keeps the invitation and what the team changed in it. A second try gets a new one with the same choices. Another round replaces it.
   - It copies the camera checks of the round, and the topic and people of a group discussion round. A topic that no longer exists refuses the move with a clear message; in bulk only for that person.
   - When the round leaves the topic to a choice for each person (`choose_at_plan`), no invitation is made until the team chooses the topic with `POST /applications/{id}/voice-invitation`. Until then the candidate sees `not_ready`.
   - The link and the code of 6 characters are derived from the invitation's ID and `SECRET_KEY`; only hashes are stored.
2. **Open.** `POST /candidate/voice-interview/open` with the session of the personal page finds the invitation and sets the interview cookie. It makes a missing one, for people whose time is older than this rule. A withdrawn one stays withdrawn until the team offers another time.
3. **Consent.** Nothing starts and nothing is recorded before the candidate agreed to the current notice. The recording is required: without it there is no interview. Someone who agreed to an older notice, or to less than what is recorded now, is asked again.
4. **Join.** Refused with 503 `recording_unavailable` when recording is off or has no storage, before a credit is used. Then it creates the session, builds and checks the plan, uses a credit and sends one agent to the LiveKit room.
5. **Call.** The agent claims the session and saves everything as [records](../../verviq-live-interview-contract.md).
6. **End.** The answers are handed in and a job writes the assessment. A person decides.

A [group discussion with AI participants](group-discussions.md) is a round and a call of its own, with [its own score](group-discussion-scores.md). It uses the same invitation, room and recording, but has no interviewers and no answers to assess.

## In person

`place: in_person` holds the interview at the company, on one computer for each interviewer, at most three. Code: `src/interview_stations`, `voice_agent/stations.py`.

1. HR creates the invitation with an address. The candidate gets time and place, never the code.
2. From 30 minutes before, someone types the code on each computer and picks an interviewer. A row in `interview_station` belongs to the role, because agent IDs do not exist before Start.
3. Each computer sends the levels of one spoken sentence. The largest difference between voice and background is suggested. With less than 3 dB between the best two, or a missing value, it is the middle computer. HR chooses.
4. The candidate agrees on the microphone computer, and HR presses Start. This creates the session and uses the credit.

**One microphone.** A partial unique index allows one per invitation, LiveKit lets only that computer publish, and the agent listens to one participant. During the call only the agent moves it, through `POST /internal/interviews/{id}/microphone`: for HR's wish when nobody speaks, or after 10 seconds without a track. The old permission is taken away before the new one is given.

**Echo.** A browser removes only the sound of its own computer. So the agent does not listen while an interviewer speaks and for a short tail after it (`ECHO_TAIL_S`). Nobody can interrupt an interviewer by voice.

**Never on one screen by mistake.** The virtual entry refuses an in-person code, and the personal page refuses the interview step while such an invitation is active.

**Not possible in person:** group discussions, camera checks and video.

To tune on real computers: `ECHO_TAIL_S` (0.4 s) and `SPEAKER_DELAY_S` (0.2 s) in `voice_agent/runner.py`, and `SAME_LEVEL_DB` (3) in `src/interview_stations/constants.py`.

## Email after an early end

When the candidate ends the interview, by voice or with the End button, `email_interview_ended` adds the email `interview_ended`: thank you, the answers are saved, a person decides. It goes out once for each call. The page also ends the call like this when someone leaves it too often, so the text only says that the interview ended early. Other ends send no email, and neither does a group discussion.

## Emails about an invitation

`voice_interview_virtual` has time, link and code; `voice_interview_in_person` has time, address and room. The message saves placeholders, and the worker fills in the link and the code. A message about a withdrawn invitation fails instead of going out.

While an in-person invitation is active, `interview_invite` and `new_time` become `voice_interview_in_person`, because they ask people to join online. This cannot help before the invitation exists: then offer the time with `notify: false`.

## Who decides what

Python runs the interview; the language model reads a reply and proposes. The orchestrator checks each proposal:

- **Next question:** required questions first, then the skill that was just mentioned, then the interviewer who asked least. Nobody asks more than two main questions in a row.
- **Follow-up:** must be a real question, about a known skill, not a repeat, not about a private matter, and asked by an interviewer of this part. Otherwise the follow-up a person approved is used, or the next question.
- **Required questions** are asked word for word.
- **Hints:** 2 per interview and 1 per question, counted in the saved state.
- **Other language:** asks once for English, keeps the original text and leaves a note. An uncertain case is never a violation.
- **Out of time:** goes to the closing part.
- **Role:** only the technical interviewer and the domain expert ask how a technology works. Managers, HR and culture ask about the same skill from their own side. This is a rule in the prompts for follow-ups, the extra question, must-ask questions and resume questions (`ROLE_RULE`). A question that was already approved is never changed or moved: rewrite it in the round.
- **Wish to end:** the candidate asks to stop, or says that the job is not for them, such as another field or tech stack. The agent asks once more, and only a yes ends the interview (`candidate_ended`). Lacking one skill is a normal answer. After "no" it asks the question again.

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

Old interviews without a round have no sections: one panel of three interviewers asks about the job's skills.

**Must-ask questions and time.** They are asked even after the time of a section is over. The agent keeps 90 seconds free for each one that waits (`must_ask_reserve_s`): with less, follow-ups and optional questions are skipped. Only the total time stops them. A must-ask question that was never asked leaves the round without a score; it is never a zero.

**Questions about the resume.**

- `prepare_resume_questions` starts when the interview time is set, and when a resume arrives after that. The number follows the mix that HR approved.
- Name, contact details and personal lines are removed before AI reads the resume. Each question needs a skill of the round and a quote that is really in the resume. `interviews/utils.is_personal` refuses personal topics, also when a person edits.
- They are saved in `candidate_question`. HR can change or remove them until the first try starts. Without a readable resume, only the must-ask questions are asked.

## When something breaks

| Problem | What happens |
|---|---|
| Candidate loses the connection | The clock stops. The agent waits 180 s, then the team decides |
| In person: a computer or the microphone is lost | The clock stops. HR can let another computer speak for it. After 10 minutes the team decides |
| Agent process stops | Its lease ends after 30 s. The worker sends another agent, which goes on from the last checkpoint. After 6 agents or 10 minutes the team decides |
| API not reachable | Records wait in a file and are sent in order later |
| Speech or model fails | Tried again, then the planned question is used |
| Nobody joins | Marked as a no-show when the time is over |
| Candidate's data is deleted during the call | The call and its recording stop, and the file is deleted |
| Recording cannot start | The call ends, see below |
| Recording breaks off later | The interview goes on; what was recorded is kept and the part shows as failed |

**No interview without a recording.** `stop_unrecorded` ends a live call when no part was ever recorded: the start failed, was refused for too many recordings at once, or the provider reported a failure in the first seconds.

- The session becomes `failed` with `end_reason` = `recording_failed`, and the room closes. The agent also loses the ownership at its next heartbeat.
- The attempt stays open. Joining again uses the same session, sends a new agent and tries to record again, without a second credit. As with every lost connection, this is possible for 10 minutes.
- After 3 tries the attempt waits for the team (`needs_team`). When the team lets them continue, there are 3 more.
- Tries are counted from the rows of `interview_recording`. A failed start is not one of the 3 parts of a recording.

## Jobs and regular work

The existing worker (`python -m scripts.worker`) runs all of it. Jobs do not use Redis; only [camera checks](proctoring.md) do. They are rows in `background_job`, with one unfinished job for each piece of work, 3 tries and a time limit of 5 minutes.

| Job | Work |
|---|---|
| `evaluate_interview` | Assessment with evidence, missing points and limits |
| `email_interview_ended` | Adds the email after the candidate ended the interview early |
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
3. Recording is required, so **no voice interview starts without it**: configure B2, set `RECORDING_ENABLED=true`, use a LiveKit project with Egress, and install FFmpeg for the worker (it is in the Docker image).
4. If both `OPEN_AI_API_KEY` and `OPEN_AI_KEY` are set, `OPEN_AI_API_KEY` wins. Keep one.

**The agent's disk.** `RECORDER_DIR` should be on a disk that survives a restart. LiveKit Cloud has none, so there an agent that dies while the API is also down can lose the last unsent records.

**Order.** Deploy the voice agent before the API: an older agent refuses plans with `place`.

**Migrations.** `b7e4a2c9d615` adds the table `interview_station` and columns for interviews in person. `b7d4e1f9a2c6` adds 8 tables and optional columns. It deletes nothing.

## Not possible today

- **Cloudinary:** not used. The project already stores files privately in Backblaze B2, and LiveKit writes there directly.
- **Pausing a recording:** LiveKit Egress cannot. The page says that the recording goes on.
- **Noticing a second voice during the call:** Deepgram Flux does not separate speakers. The check runs after the interview, on the recording.
- **Recognising other spoken languages reliably:** the speech model only knows English, so other languages often arrive as odd English words.
- **Running a candidate's code:** it is only read.
