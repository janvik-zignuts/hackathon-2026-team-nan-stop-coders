# Voice interviews: change 05, email after an early end

- **Date:** 2026-12-26
- **Status:** implemented in the working tree of `develop`; not committed or deployed
- **Verification:** static review only
- **Changes:** [initial note](2026-12-25-voice-interview-initial.md), [change 04](2026-12-26-voice-interview-change-04.md)

A candidate can tell the interviewer in their own words that they want to stop, for example because the job is in another field. The interviewer asks for confirmation. After a yes, the call ends as before with `candidate_ended`, and the candidate gets an email.

## Before and after

| Part | Before | Now |
|---|---|---|
| `template` in `GET /api/v1/messages` and the message preview | | New value `interview_ended` |
| Email after the candidate ended the interview, by voice or with End | None | `interview_ended`, once for each call |
| `verviq.ended` = `candidate_ended` | After a fixed set of phrases | Also after other wordings. The value is the same |

No endpoint, field, permission or error changed. The email has no link, score or reason. It only says that the interview ended early, because the page also sends `candidate.end_requested` when someone leaves it too often. A group discussion sends none.

## What the frontend has to do

- **Message list:** show a label for `interview_ended`. Done in `campaignOps/types.ts` and `display.ts`: "Interview ended early".
- **End page:** nothing. It can say that an email follows.

## Other effects

- **Breaking changes, migration and settings:** none
- **Rollout:** restart the worker before the API, because it handles the new job `email_interview_ended`. Deploy the voice agent too
