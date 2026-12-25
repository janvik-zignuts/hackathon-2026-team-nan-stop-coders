# Live voice interview: initial note

> **Replaced** by the [voice interview note](2026-12-25-voice-interview-initial.md). `POST /dev/voice-session` no longer exists. Kept as history.

- **Date:** 2026-12-25
- **Status:** the development API is implemented on `feat/voice-agent`, not merged or deployed. The candidate API is **pending**. See [what is ready](#what-is-ready)
- **Base path:** `<API_ORIGIN>/api/v1`
- **OpenAPI tag:** `dev`. The `internal` tag is for the voice agent only: the frontend never calls it.
- **Error wrapper and the `Origin` rule:** see the [login note](2026-12-25-auth-initial.md)

## What is ready

| Part | State |
|---|---|
| `POST /dev/voice-session` | Implemented. Tested with a local database and a fake LiveKit; no real LiveKit call was made |
| Voice agent | Implemented on the same branch. Whole interviews were tested in text mode only. The room behaviour below was read from the code and the installed `livekit-agents` 1.9.7, and has not been seen in a real call |
| `POST /interviews/{id}/voice-session` for candidates | **Pending. It does not exist.** Its path, login and body can still change |
| Links that candidates open | **Pending.** Nothing creates them yet |
| Frontend page | Not started. The two frontend packages are not installed, so their component names below need a check when you add them |

## How it works

1. The page asks the backend for a voice session and gets `url`, `token` and `room`.
2. The backend creates a LiveKit room and sends the voice agent to it.
3. The browser connects to LiveKit with `url` and `token`, and turns the microphone on.
4. The agent greets the candidate and runs the whole interview by voice. The page only shows its state; it never sends answers to our API. The only thing it sends to the agent is the message that ends the interview.

There are no LiveKit, Deepgram or OpenAI keys in the frontend. It gets only the three values above.

## Endpoint

| Method and path | Operation ID | Who | Body | `data` |
|---|---|---|---|---|
| `POST /dev/voice-session` | `start_dev_voice_session` | Anyone, only when the backend runs with `DEBUG=true` | optional `interview_id` | `url`, `token`, `room` |

`interview_id` is a UUID or `null`. The body can be left out.

- **Without an ID:** starts the built-in sample interview (React Developer, three interviewers) in a new room each time. Nothing is saved in the database.
- **With an ID:** starts that interview. Its status must be `scheduled` or `live`. Calling again returns a new token for the same room. It does not send a second agent while one is active.

```json
{"interview_id": "550e8400-e29b-41d4-a716-446655440000"}
```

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

**Token:** it works for 10 minutes and is only needed to join, so a longer call continues. Ask for it when the candidate presses "Start", and connect at once: the agent leaves if nobody joins within 3 minutes. To rejoin, call the endpoint again. Never store the token or put it in the address.

## Errors

| Status | When | What the frontend does |
|---|---|---|
| 403 | The request did not come from the frontend | Check `FRONTEND_URL` and `CORS_ORIGINS` in the backend |
| 404 | The interview does not exist | Show the message |
| 404 | The backend runs without `DEBUG=true`, so the route does not exist | Developers only: set it locally |
| 409 | The interview has already ended | Show that the interview is over; no retry |
| 422 | `interview_id` is not a UUID | Developers only: fix the ID |
| 503 | LiveKit is not configured or did not answer | Show the message and a "Try again" button |

The answer can take up to 12 seconds. The 15-second limit in `src/lib/api/client.ts` is enough.

## In the room

Packages needed: `livekit-client` and `@livekit/components-react`.

There are two participants. The candidate's identity is always `candidate`. If the same interview is opened in a second tab, the new connection replaces the old one.

**One agent participant with one audio track** speaks for all interviewers, with a different voice for each. Do not wait for more participants. Read who is speaking from its participant attributes, and listen for attribute changes:

| Attribute | Values | Use |
|---|---|---|
| `verviq.agent_id` | UUID | Changes when another interviewer takes over |
| `verviq.display_name` | such as `Ananya` | Name of the current interviewer |
| `verviq.role_type` | `hr`, `technical`, `manager`, `culture`, `domain_expert` | Label or picture |
| `verviq.error` | A sentence that can be shown | The interview could not start |
| `verviq.ended` | `completed`, `time_up`, `abusive`, `candidate_left`, `candidate_paused`, `candidate_ended`, `error` | The interview is over, and why |
| `lk.agent.state` | `initializing`, `idle`, `listening`, `thinking`, `speaking` | Set by LiveKit, for the speaking animation |

An attribute is missing until it is first set. The `verviq.` names of the interviewer are not set yet when the agent joins, so show a neutral state until then.

After `verviq.ended`, the agent waits about 2 seconds and closes the room. After `verviq.error`, it waits about 2 seconds and leaves. Keep the value when it arrives, because the attributes disappear with the agent.

### Captions

LiveKit sends the text of both sides as text streams with the topic `lk.transcription`:

- The sender's identity shows who spoke: `candidate`, or the agent.
- `lk.segment_id` identifies one part of the speech. `lk.transcription_final` is `"true"` when that part is finished.
- **Agent:** one stream for each part, which grows while the agent speaks. Add the pieces together.
- **Candidate:** each update is a new stream with the full text so far. Replace the earlier text that has the same `lk.segment_id`.

In `@livekit/components-react`, look at `useTranscriptions` and `useVoiceAssistant`.

### What the candidate can do

The token allows the **microphone only**. The camera, screen sharing and changing one's own attributes are refused. Data messages are allowed for one purpose only, [ending the interview](#ending-the-interview); the agent ignores all others. There is no typed chat. Do not show controls for these.

## Screens and states

| State | When | What the page does |
|---|---|---|
| Before the call | The page opens | Microphone check with a level meter and device choice. Suggest headphones, because the agent can hear itself through loudspeakers |
| Microphone denied | The browser refuses access | Explain how to allow it, and offer to try again. Do not ask for a voice session before the microphone works |
| Starting | After "Start" | Loading. Disable the button, so it is not pressed twice |
| Sound blocked | The browser does not play audio by itself | Connect from the click on "Start", which normally allows sound. If playback is still blocked, show an "Enable sound" button that calls `room.startAudio()` |
| Waiting for the interviewer | Connected, but no agent | The agent can need 10 to 20 seconds to start. Show "Your interviewer is joining…", and after 30 seconds without an agent, show "The interviewer could not join" with "Try again": disconnect, then call the endpoint again |
| In the call | The agent is present | Interviewer's name and role, state, captions, "Mute" and "End" |
| Ending | "End" is confirmed | "Ending the interview…". See [Ending the interview](#ending-the-interview) |
| Muted | "Mute" is pressed | Show it clearly: the agent hears nothing and will ask whether the candidate is there |
| Reconnecting | LiveKit reports `Reconnecting` | Show a message and wait: LiveKit tries by itself |
| Disconnected | The connection is lost before `verviq.ended`, and "End" was not pressed | Offer "Rejoin", which calls the endpoint again. The agent waits **60 seconds** for the candidate, then ends with `candidate_left` |
| Could not start | `verviq.error` is set | Show its text. No retry |
| Ended | `verviq.ended` is set | Show the end page for its reason |

Texts for the end page:

| `verviq.ended` | Meaning |
|---|---|
| `completed` | All rounds are done |
| `time_up` | The total time is over |
| `candidate_paused` | The candidate asked to continue later. There is no way to continue yet, so say that the hiring team will contact them |
| `candidate_ended` | The candidate ended early: they pressed "End", or asked the interviewer by voice and confirmed it. So it can arrive without a click on "End". Thank them; the answers so far are saved |
| `candidate_left` | The connection was lost, and the candidate did not come back in time |
| `abusive` | Ended because of the candidate's language. Use neutral words |
| `error` | A technical problem. Say that the answers so far were saved, only if that is agreed with the team |

Never show scores, and never say whether the candidate passed.

### Ending the interview

Do not only disconnect: the agent would wait 60 seconds and save `candidate_left`. Send this data message instead:

```ts
await room.localParticipant.publishData(
  new TextEncoder().encode(JSON.stringify({ type: 'end_interview' })),
  { reliable: true },
);
```

1. Show the "End" button only when `verviq.agent_id` is set. Before that, the agent does not listen for the message yet.
2. Ask for confirmation.
3. Send the message once, turn the microphone off, and show "Ending the interview…". Stay connected.
4. The agent stops speaking, saves the answer it has already heard, and says one short goodbye. Keep its sound on.
5. It then sets `verviq.ended` and closes the room. Show the end page for the value.
6. If nothing has arrived after 15 seconds, disconnect and show the end page for `candidate_ended`.

The value is `candidate_ended`. When all questions were already done, it is `completed`, or `time_up` if the interview had run out of time.

If the tab is closed right after the message was sent, the interview still ends at once. Closing it without the message counts as a lost connection. A sentence that the candidate is still saying when they press "End" may not be saved.

## Frontend changes needed

1. Add `livekit-client` and `@livekit/components-react`.
2. Add the endpoint to `src/lib/api/urls.ts`, and call it through `src/lib/api/client.ts`.
3. Build the interview view as a component that takes a function which returns `{url, token, room}`. Then the candidate API can replace the development API without other changes.
4. Use it on a development page now. The real page belongs under `/invite/[token]`, once the candidate API exists.
5. Turn the mock API off: remove `NEXT_PUBLIC_API_MOCKING` from `.env.local`, because a real call cannot be mocked. This also turns off the mocks of every other page.
6. The microphone works only on `https://` or `http://localhost`. If the app sends a `Content-Security-Policy` or `Permissions-Policy` header, allow the LiveKit address and the microphone.

## Running it locally

1. In the backend's `.env`, set `DEBUG=true` and the LiveKit, Deepgram and OpenAI values.
2. Start the voice agent, and then the API. They are two processes; the commands are in the [README](../../../README.md).
3. Set `API_ORIGIN` in the frontend to the backend's address.

## Environment variables

- **Backend:** `DEBUG`, `INTERNAL_SERVICE_TOKEN`, `LIVEKIT_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET`. Each has a default, so the API starts without them.
- **Voice agent:** listed in `.env.example` under "Live interview agent"
- **Frontend:** none new

## Known limits

- The development API needs no login, so `DEBUG` must stay `false` on every shared or public server.
- If the agent stops unexpectedly and the candidate rejoins, a new agent starts the interview from the beginning.
- If no agent process is running, the room stays empty. Start the agent, then use a new room, or wait 10 minutes for the empty room to close.
- There is no API yet to list interviews, or to read their questions, answers or status.
- Not tested: a real LiveKit call, sound, captions, rejoining, and any browser.
