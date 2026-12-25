# Live voice interview: change 01, candidates speak their interview round

- **Date:** 2026-12-25
- **Status:** implemented on `feat/voice-interview-rounds`; not merged or deployed; static checks only, not run
- **Changes:** [initial note](2026-12-25-live-interview-initial.md). Its parts about the room, captions, screens and ending the call stay valid
- **Breaking changes:** none. Run `alembic upgrade head` first
- **Rules:** [voice-interview.md](../../backend/logic/voice-interview.md)

The candidate API that was pending now exists. It replaces the planned `POST /interviews/{id}/voice-session`.

## New endpoint

| Method and path | Operation ID | Who | Body | `data` |
|---|---|---|---|---|
| `POST /candidate/attempts/{attempt_id}/voice-session` | `start_candidate_voice_session` | The candidate, with the candidate cookie | none | `url`, `token`, `room` |

```json
{
  "status_code": 200,
  "message": "The voice session is ready.",
  "data": {
    "url": "wss://example.livekit.cloud",
    "token": "<LIVEKIT_TOKEN>",
    "room": "interview-550e8400-e29b-41d4-a716-446655440000"
  }
}
```

## Steps on the page

1. Check the microphone.
2. Start the round: `POST /candidate/steps/{step_id}/attempts` with `{"mode": "voice"}`.
3. Call the new endpoint and join the room with `url` and `token`.
4. During the call, send `POST /candidate/attempts/{attempt_id}/heartbeat` every 10 seconds, the same as in a typed interview. Without it, the clock pauses after 20 seconds.
5. When `verviq.ended` arrives, load `GET /candidate/attempts/{attempt_id}` and show the page for its `state`:

| `verviq.ended` | `state` | Page |
|---|---|---|
| `completed`, `time_up`, `candidate_ended`, `abusive` | `submitted` | Finished |
| `candidate_paused` | `needs_team` | The company will contact them |
| `candidate_left`, `error` | `open` or `dropped` | "Continue the interview" (call the new endpoint again), or "Continue by typing" |

The state can follow a second or two after `verviq.ended`. If it is still `open` after a normal end, load it again a few times, and then call `POST /candidate/attempts/{attempt_id}/submit`.

## Typing instead

Offer it when the microphone does not work, or when the new endpoint answers 503.

1. Leave the room.
2. `PATCH /candidate/attempts/{attempt_id}/mode` with `{"mode": "text"}`.
3. `GET /candidate/attempts/{attempt_id}/interview`. It continues with the next question. If `current` is null and the state is `open`, every question was asked: submit.

Answered questions are not asked again. The mode never affects the score.

## Errors of the new endpoint

| Status | When | What to do |
|---|---|---|
| 401 | No candidate session | Ask them to open their personal link again |
| 404 | Not an interview of this candidate | Show the message |
| 409 | Finished, needs the team, or approved for typing only | Load the attempt again and show its state |
| 409 | The time is over, or every question is answered | Show the message and a "Submit" button |
| 503 | Voice is not available | Offer to try again, or to type |
