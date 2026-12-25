# Voice interviews: initial

- **Date:** 2026-12-25
- **Status:** implemented on `feat/interview-engine`; not merged or deployed; static checks only, not run
- **Breaking changes:** none for the written interview. Run `alembic upgrade head` first (`b7d4e1f9a2c6`)
- **Rules:** [voice-interviews.md](../../backend/logic/voice-interviews.md) · **Room messages:** [live contract](../../verviq-live-interview-contract.md)

Base path `/api/v1`, same-origin through the Next.js rewrite. Every answer is `{status_code, message, data}`. Refusals carry a code in `data.reason`.

## Candidate

Authentication: the cookie `voice_interview`, set by the first call for 7 days. It belongs to one invitation, so a replaced or withdrawn invitation lets nobody in. It is not the cookie of the candidate portal. There is no login. Writes are accepted only from the frontend's own address.

| Method and path | Operation | Purpose |
|---|---|---|
| `POST /public/interview-invitations/open` | `open_interview_invitation` | `{token}` or `{code}`, not both. Sets the cookie. 30 tries per hour and network |
| `GET /candidate/voice-interview` | `get_voice_interview` | Everything to show before the call |
| `POST /candidate/voice-interview/consent` | `accept_voice_interview_consent` | `{version, accepted: true, monitoring_version}` |
| `POST /candidate/voice-interview/session` | `join_voice_interview` | Starts, or joins again. Returns `{session_id, url, token, is_new}` |
| `GET /candidate/voice-interview/session` | `get_voice_interview_session` | Chat and questions after a reload; `is_saved` |
| `POST /candidate/voice-interview/events` | `add_voice_interview_events` | Up to 50 page events, each with its own `id` |
| `POST /candidate/voice-interview/end` | `end_voice_interview` | Only when `candidate.end_requested` got no reaction |

`state` of the interview:

| State | Page shows |
|---|---|
| `upcoming` | Countdown with `server_now`, not the computer's clock. The waiting room opens at `waiting_room_at` |
| `open` | "Enter the interview room" |
| `running` | Go back in |
| `stopped` | A technical stop; the company decides |
| `finished` | The end |

Refusals: `not_found`, `revoked`, `expired` when opening; `consent_needed`, `consent_changed`, `too_early`, `not_open`, `finished`, `stopped`, `text_only`, `started_in_writing`, `no_credits` when agreeing or joining. 401: ask for the code. 429: too many tries. 503: LiveKit is not available.

```json
{"status_code": 409, "message": "Your interview has not opened yet. Please come back at your time.", "data": {"reason": "too_early"}}
```

The LiveKit token opens one room, works for 10 minutes to connect, and must stay in memory.

### Built in this change

| Part | File |
|---|---|
| Routes `/interview` (code) and `/interview/[token]` (link) | `src/app/interview/` |
| Code, consent, computer test, waiting room, call, result | `src/features/interview/components/` |
| Our own messages in the call: time, question, chat | `useInterviewEvents.ts`, `useChat.ts` |
| Checked message types | `src/features/interview/roomEvents.ts` |
| New packages | `livekit-client` 2.26.3, `@livekit/components-react` 2.9.26 |

LiveKit's React package does the connection, sound, mute, camera, screen sharing, captions, device lists and the volume meter. Do not write these again.

Shared files changed: `urls.ts` (paths), `errors.ts` (`reason`), `queryClient.ts` (an ended candidate cookie no longer signs a team member out).

Decisions that differ from the design:

- **Camera:** asked for only when the interview records video. Otherwise nobody would see it.
- **Leave:** ends the interview. "Pause" is a button of its own.
- **Question count:** no total, because follow-ups change it.
- **Pause:** turns the microphone off, and on again afterwards.
- **Internet test:** measures the time of a real request. It is not a speed test.

## Hiring team

Login cookies; the organisation of the session. Reading needs `candidates.read`, or `candidates.review` for assigned campaigns. Changing needs `candidates.update`. Another organisation's record gives 404.

| Method and path | Purpose |
|---|---|
| `POST /applications/{id}/voice-invitation` | Invite. The answer has `url` and `code` |
| `GET /applications/{id}/voice-invitation` | The current one, without link and code |
| `GET /applications/{id}/voice-invitation/link` | The same `url` and `code` again. Needs `candidates.update`. See [change 02](2026-12-26-voice-interview-change-02.md) |
| `POST /applications/{id}/voice-invitation/revoke` | Withdraw |
| `GET /applications/{id}/voice-interviews` | Every try |
| `GET /voice-interviews/{id}/transcript` | Questions, answers, lines and chat |
| `GET /voice-interviews/{id}/events` | What happened. Notes for a person, never a mark |
| `PUT /voice-interviews/{id}/events/{event_id}/review` | `{review, note}` |
| `GET /voice-interviews/{id}/evaluation` | `{status, evaluation, marks_hidden}`. Hidden from an interviewer until they have rated |
| `POST /voice-interviews/{id}/evaluation` | Assess again |
| `GET /applications/{id}/recordings` | Recordings with their state |
| `POST /applications/{id}/recordings/{rid}/link` | Private link for a few minutes. Do not store it |
| `GET /platform/voice-interviews/{id}/errors` | Verviq staff only |

```json
{
  "starts_at": "2026-12-26T05:00:00Z",
  "ends_at": "2026-12-26T06:00:00Z",
  "time_zone": "Asia/Kolkata",
  "minutes": 30,
  "recording_mode": "audio",
  "questions": [{"text": "Tell me about a system you designed.", "skill": "System design", "asked_by": "domain", "is_practical": false}]
}
```

In a campaign, leave the times and `minutes` out. No email is sent: the team copies the link or the code. A saved email would keep both readable for everyone who can read messages.

Background states:

| What | Values |
|---|---|
| Evaluation `status` | `none`, `processing`, `ready`, `failed`. Poll every 3 s until it is ready or failed |
| Recording `status` | `starting`, `active`, `ending`, `complete`, `failed` |
| Recording `processing_status` | `waiting`, `ready`, `original` (playable, not made smaller), `failed`, `deleted` |
| `speaker_analysis` | `unavailable`, `waiting`, `ready`, `failed` |

**Not built in the frontend:** all screens of this section (inviting, transcript, player, events, assessment). The endpoints exist.

## Internal

`/internal/interviews/{id}/claim|heartbeat|records|recording` are for the voice agent only, with the service token. `/livekit/webhooks` checks LiveKit's signature and age.

## Verification

Reading, import and OpenAPI build, Ruff, Pyright, TypeScript and ESLint. No test, call, migration or request was run.
