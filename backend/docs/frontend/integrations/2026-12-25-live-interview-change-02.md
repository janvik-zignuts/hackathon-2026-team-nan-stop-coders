# Live voice interview: change 02, recording and transcript

- **Date:** 2026-12-25
- **Status:** implemented on `feat/voice-interview-rounds`; not merged or deployed; static checks only. No call was recorded yet
- **Changes:** [change 01](2026-12-25-live-interview-change-01.md)
- **Before use:** run `alembic upgrade head`, and restart the API, the worker and the voice agent

| API | Who | Use | Errors |
|---|---|---|---|
| `GET /candidate/attempts/{attempt_id}/interview` | Candidate | New field `recording`: `{text, version, allowed}`, or null when never recorded | As before |
| `PUT /candidate/attempts/{attempt_id}/recording` (`answer_recording_question`) `{allowed, version}` | Candidate | Allow or refuse, before the call | 409: finished, never recorded, or the text changed |
| `GET /applications/{application_id}/attempts/{attempt_id}/transcript` (`get_interview_transcript`) | `candidates.read`, or `candidates.review` when assigned | What was said, by call | 404 |
| `GET /applications/{application_id}/attempts/{attempt_id}/calls/{call_id}/recording` (`get_interview_recording`) | The same | A link for 2 hours: `url`, `expires_at` | 404: none, 409: not ready, 503: storage |

- Nothing is recorded without `allowed: true`. The interview goes on when a recording fails.
- Recordings are deleted after the organisation's retention time (90 days without a setting), when the candidate says no later, or when their data is deleted.
- Must-ask questions are now asked after the time of a section is over. Only the total time ends the call.
- **Breaking changes:** none. No new environment variables: the file storage and LiveKit settings are used.
