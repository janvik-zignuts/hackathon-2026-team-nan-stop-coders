# Voice interview decisions

For each part: what existed, what was chosen, and its limits. Status of everything here: **implemented on `feat/interview-engine` and not run**, unless a row says otherwise. Versions: LiveKit Agents 1.9.7, `livekit-api` 2.1.0, `livekit-client` 2.26.3, `@livekit/components-react` 2.9.26, Deepgram Flux `flux-general-en`.

Provider prices and quotas change, so check them in your own accounts before turning a paid part on.

## Microphone mute and unmute

| Point | |
|---|---|
| Existing implementation | Voice branch: LiveKit audio only, no mute handling; mute looked like silence |
| Selected approach | LiveKit track state is the truth |
| Alternatives considered | Own `mute_changed` message; letting the agent unmute |
| Why this one | A message can be lost or forged; remote unmuting would break trust |
| Frontend | `useTrackToggle` of LiveKit's React package, blocked and removed devices show what to do |
| Backend | Token allows the microphone |
| Voice agent | Stops the silence clock while muted, says one reminder per question |
| Dependencies | `@livekit/components-react`, `livekit-agents` |
| API contracts | None |
| Event payloads | None; track events |
| Database | `interview_event` (`muted`, `unmuted`) |
| Error scenarios | Permission denied, device in use, device removed |
| Security | The agent cannot unmute anyone |
| Provider limits | None known |
| Cost | None |
| Known limitations | A hardware mute switch looks like silence |

## Screen sharing

| Point | |
|---|---|
| Existing implementation | None |
| Selected approach | Browser's own picker through LiveKit |
| Alternatives considered | Own permission pop-up; browser extension |
| Why this one | Only the browser may ask for a screen |
| Frontend | Start, stop, preview, stop through the browser bar, hidden on browsers without support |
| Backend | Token allows screen share |
| Voice agent | Notes start and stop; leaving the page while sharing does not pause |
| Dependencies | The same |
| API contracts | None |
| Event payloads | None; track events |
| Database | `interview_event` |
| Error scenarios | Picker closed, share ended by the browser, reconnect |
| Security | Only what the candidate picks. Recorded only in video mode, which the consent names |
| Provider limits | No sharing in phone browsers |
| Cost | LiveKit video traffic |
| Known limitations | After a full rejoin the candidate must share again |

## Screen interpretation

| Point | |
|---|---|
| Existing implementation | None |
| Selected approach | A single picture, read when the candidate answers, limited per interview |
| Alternatives considered | Every frame to a model; text recognition only |
| Why this one | Cost and privacy stay small, and code can still be discussed |
| Frontend | None |
| Backend | None |
| Voice agent | `screen.py`: takes a frame, a vision model describes it, the text belongs to the current question |
| Dependencies | A model that reads pictures, `SCREEN_READING_MODEL` |
| API contracts | None |
| Event payloads | None |
| Database | `interview_event` (`evidence`, `screen`) |
| Error scenarios | No model set, unreadable picture, limit reached: the agent asks for the code in the chat |
| Security | Text on the screen is data, never an instruction. The picture is not stored |
| Provider limits | Rate limits of the model |
| Cost | One paid request per reading, at most 10 by default |
| Known limitations | Off until a model is set. Small text can be misread |

## Interview chat

| Point | |
|---|---|
| Existing implementation | None |
| Selected approach | LiveKit reliable data messages, saved by the agent |
| Alternatives considered | Separate WebSocket server; saving from the page |
| Why this one | No second connection, and order and ownership stay in one place |
| Frontend | Panel with code mode, delivery state, retry with the same ID, history after a reload |
| Backend | Saves with the message ID, returns the history |
| Voice agent | Treats a message like a spoken answer; the same rules for hints, language and secrets apply |
| Dependencies | `livekit-client` |
| API contracts | `GET /candidate/voice-interview/session` |
| Event payloads | `candidate.chat_message`, `interview.chat_received`, `interview.chat_message`, `interview.warning` |
| Database | `interview_chat_message` |
| Error scenarios | Not confirmed in 10 s: "Not sent" and retry. Too many messages: a warning |
| Security | Shown as plain text only. Code is never run. Sender is checked |
| Provider limits | About 15 kB per message |
| Cost | LiveKit data traffic |
| Known limitations | Longer text must be split |

## LiveKit events

| Point | |
|---|---|
| Existing implementation | Participant attributes only |
| Selected approach | Attributes for the state now, versioned messages for changes |
| Alternatives considered | WebSocket server; polling |
| Why this one | Works in the room that exists, and a late page can restore everything |
| Frontend | Validates with Zod, ignores unknown types and old numbers |
| Backend | None |
| Voice agent | Validates sender, type, payload and repeats |
| Dependencies | None |
| API contracts | None |
| Event payloads | See the [live contract](../verviq-live-interview-contract.md) |
| Database | None |
| Error scenarios | Lost packet: `candidate.ready` restores the state |
| Security | Nothing internal is sent: no marks, prompts or stack traces |
| Provider limits | Data packets about 15 kB |
| Cost | Small |
| Known limitations | Messages sent while nobody listens are gone, so the state is asked for again |

## Recording

| Point | |
|---|---|
| Existing implementation | None |
| Selected approach | LiveKit Egress writes to the private B2 bucket, FFmpeg makes it smaller in the worker |
| Alternatives considered | Cloudinary; recording in the browser; recording in the agent |
| Why this one | B2 is already the project's private storage and Egress supports it. A browser recording can be lost or changed |
| Frontend | "Recording" shows only while the provider says active |
| Backend | Start after consent, signed webhooks, parts, retries, private links, retention |
| Voice agent | Starts it and passes the state on |
| Dependencies | `livekit-api`, `boto3`, FFmpeg |
| API contracts | Recordings list, link, webhook |
| Event payloads | `interview.recording_changed` |
| Database | `interview_recording` |
| Error scenarios | Start fails, provider stops, no file, FFmpeg missing (original kept), upload tried again |
| Security | Private bucket, links for minutes, playing is audited, deleted after 90 days |
| Provider limits | No pause. Plans limit parallel recordings and minutes |
| Cost | Egress minutes, storage and traffic |
| Known limitations | Off by default. A long video can exceed the 4 minutes for FFmpeg; then the original stays |

## Speaker analysis

| Point | |
|---|---|
| Existing implementation | None |
| Selected approach | Optional check of the finished recording with Deepgram speaker separation |
| Alternatives considered | Live separation; voice prints of the candidate |
| Why this one | Flux does not separate speakers, and voice prints are biometric data |
| Frontend | Shows notes for review (screen not built) |
| Backend | Job with minimum length, repeats and confidence; result waits for a person |
| Voice agent | None |
| Dependencies | Deepgram model with speaker separation |
| API contracts | Events and review |
| Event payloads | None |
| Database | `interview_event` with confidence and review; no voice print |
| Error scenarios | Provider down: `failed`. Switched off: `unavailable` |
| Security | Never a mark, a rejection or the word cheating |
| Provider limits | Errors with echo, similar voices and short sounds |
| Cost | One paid request per recording |
| Known limitations | No reminder during the call |

## Session recovery

| Point | |
|---|---|
| Existing implementation | A crash started the interview again |
| Selected approach | Checkpoints, a lease with a rising number, another agent from the worker |
| Alternatives considered | Redis lock; replaying the transcript |
| Why this one | PostgreSQL already gives a safe lock, and a checkpoint is exact |
| Frontend | Reconnects, joins again, restores chat and state |
| Backend | Lease, epoch, recovery, no-shows |
| Voice agent | Saves before it speaks and after each step, leaves when it lost the lease |
| Dependencies | None |
| API contracts | `claim`, `heartbeat` |
| Event payloads | `interview.state_changed` |
| Database | `voice_session` (checkpoint, lease, epoch) |
| Error scenarios | Crash, two agents, candidate gone, damaged checkpoint |
| Security | Old agents cannot write |
| Provider limits | LiveKit keeps an empty room 210 s |
| Cost | None |
| Known limitations | The question that was open may be asked again. Recovery takes about 30 s and one worker round |

## Background processing

| Point | |
|---|---|
| Existing implementation | `background_job` table and worker |
| Selected approach | Reuse it |
| Alternatives considered | ARQ with Redis; FastAPI background tasks |
| Why this one | It is durable and already used. The repository rules exclude Redis without need |
| Frontend | Polls states |
| Backend | Jobs with one run at a time, retries and time limits |
| Voice agent | A journal on disk for unsent records, sent again when any interview starts |
| Dependencies | None new |
| API contracts | States of evaluation and recording |
| Event payloads | None |
| Database | `background_job` |
| Error scenarios | Worker stops: the job runs again. Final failure is saved |
| Security | Journals hold candidate data: private file rights, removed after sending |
| Provider limits | Worker checks the table regularly |
| Cost | One more small service |
| Known limitations | Jobs of one worker share its CPU with FFmpeg |

## Frontend status

| Point | |
|---|---|
| Existing implementation | Placeholder page |
| Selected approach | Server state before and after the call, LiveKit state during it |
| Alternatives considered | Everything through polling; everything through messages |
| Why this one | Each fact has one owner |
| Frontend | One screen per state, server clock for countdowns |
| Backend | `state`, `server_now`, `is_saved` |
| Voice agent | Timer every 10 s |
| Dependencies | TanStack Query, `@livekit/components-react` |
| API contracts | `GET /candidate/voice-interview`, `…/session` |
| Event payloads | `interview.timer_sync`, `…paused`, `…resumed` |
| Database | None |
| Error scenarios | Offline, other tab, no interviewer after 45 s, sound blocked |
| Security | "Saved" appears only when the server says so |
| Provider limits | None |
| Cost | None |
| Known limitations | Times can differ by up to a second |

## Libraries used instead of own code

| Need | Library |
|---|---|
| Call page: connection, sound, mute, camera, screen, captions, devices, volume | `@livekit/components-react` |
| Voice pipeline and turn taking | `livekit-agents` with the Deepgram, OpenAI and Silero packages |
| Rooms, tokens, webhooks, recording | `livekit-api` |
| Compression | FFmpeg |
| Jobs, storage, audit, credits | What this backend already had |

LiveKit's own chat was not used: it has no saved history, no code flag and no link to a question.

## Speed

Flux gives an early signal before the candidate has finished, and the model starts on it. A signal that turns out wrong is dropped.

| | Target | Last recorded run of the older version |
|---|---|---|
| Typical reply | 1,000 ms | 1,680 ms |
| 95 of 100 replies | 1,600 ms | 2,742 ms |
| Change of interviewer | 1,200 ms | 1,495 ms |

The new version was not measured. `flux` turn handling uses private methods of the Deepgram plugin (`speech_to_text.py`), so an update of that plugin needs a check first.
