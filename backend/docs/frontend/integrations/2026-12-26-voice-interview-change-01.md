# Voice interviews: change 01, joining and own questions

- **Date:** 2026-12-26
- **Status:** implemented on `feat/voice-agent`; not merged or deployed; static checks only, not run
- **Changes:** [initial note](2026-12-25-voice-interview-initial.md)

| Endpoint | Before | Now |
|---|---|---|
| `POST /candidate/voice-interview/session` | Without LiveKit settings, the session was created and a credit used before the 503 | 503 first. Nothing is created and no credit is used |
| `POST /candidate/voice-interview/session` | With no voice agent running, joining again never called an agent | A call that no agent answered in 15 seconds is replaced by the next join |
| `POST /applications/{id}/voice-invitation` | A question with an empty `skill` gave 409 `unknown_skill` | Empty is allowed and counts as `Communication`. A name that the job does not have still gives 409 |

In the room, the interview no longer pauses when the candidate starts sharing within 5 seconds of leaving the page.

- **Joining still returns 200 when no agent is running.** LiveKit does not tell the backend whether one is available. Keep "Try again" after 25 seconds without an interviewer: it calls the same endpoint, and uses no second credit.
- **Frontend changes:** none needed
- **Breaking changes:** none
