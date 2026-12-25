# Voice interviews: change 04, start from the personal page and always recorded

- **Date:** 2026-12-26
- **Status:** implemented on `feat/complete-hiring-flow`; not merged or deployed
- **Verification:** static review only
- **Changes:** [initial note](2026-12-25-voice-interview-initial.md), [change 02](2026-12-26-voice-interview-change-02.md), [change 03](2026-12-26-voice-interview-change-03.md)

HR no longer makes or copies interview links. Offering an interview time makes the voice interview ready, and the candidate starts it from the personal page. Camera and voice are always recorded.

## Before and after

| Endpoint | Before | Now |
|---|---|---|
| `POST /candidate/voice-interview/open` | Did not exist | Starts the voice interview from the personal page |
| `GET /candidate/me`, `next_step` | No way to know voice or text | New field `interview_mode`: `voice`, `text` or null |
| `PUT /applications/{id}/interview-window`, decisions with a `window`, second try | Only saved the time | Also make the voice interview ready |
| `POST /applications/{id}/voice-invitation` | Made every invitation, also without a round | Only changes extra questions, discussion or camera checks of a round. `starts_at`, `ends_at`, `time_zone`, `minutes` and `recording_mode` are removed and ignored |
| `POST /candidate/voice-interview/session` | Went on without a recording | 503 `recording_unavailable`, before a credit is used |
| `GET /candidate/voice-interview/session` | | New `end_reason`: `recording_failed` |
| `recording_mode` in answers | `off`, `audio` or `video` | `video`, or `audio` for approved help without camera. `off` only for old interviews |

## `POST /api/v1/candidate/voice-interview/open`

- **Operation:** `open_own_voice_interview`
- **Access:** the candidate cookie of the personal page (`verviq_candidate`). Send cookies (`credentials: "include"`). No body
- **Effect:** sets the interview cookie for 7 days. It starts nothing and uses no credit. Safe to repeat, also to go on with a started interview

```json
{"status_code": 200, "message": "Welcome.", "data": {}}
```

| Status | `data.reason` | Show |
|---|---|---|
| 401 | | Ask for a new personal link |
| 404 | `expired`, `revoked` | `message` |
| 409 | `text_only` | Start the written interview instead |
| 409 | `not_ready` | `message`. The team still has to choose the discussion topic |
| 409 | `not_open`, `stopped`, `finished`, `topic_not_found`, `discussion_too_long` | `message`, then load the personal page again |
| 429 | | Try again later |

## What the frontend has to do

1. **Personal page.** For `interview_open` and `interview_in_progress`, look at `next_step.interview_mode`:
   - `voice`: call `POST /candidate/voice-interview/open`, then show the interview page that people with a link already see (`GET /candidate/voice-interview`).
   - `text`: as before, `POST /candidate/steps/{step_id}/attempts`.
2. **Notice.** The version is now 4, and everybody has to agree again. Show all sections; one says that the recording is required. Without agreement there is no interview, so do not offer a way to go on without it.
3. **Joining says 503 with `recording_unavailable`.** Show `message` and a "Try again" button.
4. **The call ends and `GET .../session` has `end_reason` = `recording_failed` with `is_saved` = false.** Say that the recording could not start and nothing is lost, with a "Try again" button that calls `POST .../session` again. This works for 10 minutes. After 3 tries the state is `stopped`: show the text for a stopped interview.
5. **HR screens.** Remove "create link" as a required step, the choice of recording, and the form for people without a round. "Show link" can stay as a help for support.
6. **Changing an interview.** `POST /applications/{id}/voice-invitation` replaces everything, so send what should stay too. A person without a round gives 409 `no_round`; without a time 409 `time_needed`.
7. **Discussion topic for each person.** When the round has `topic_source` = `choose_at_plan`, `GET /applications/{id}/voice-invitation` stays null after the time is set. Ask HR to choose the topic and send it with `group_discussion`.

## Interviews at the company

[Change 03](2026-12-26-voice-interview-change-03.md) stays, with these differences:

| Part of change 03 | Now |
|---|---|
| An invitation without a campaign, with own times and `minutes` | The person must be in an interview round with a time. Otherwise 409 `no_round` or `time_needed` |
| `recording_mode` | Not sent any more. At the company the voice is always recorded, never video |
| The team sends the first invitation | Setting the time makes a virtual one. To change it to the company, send `POST /applications/{id}/voice-invitation` with `place`, `address`, `room_name`, and `group_discussion.choice` = `off` when the round has a discussion |
| Changing the time | The place stays, and the email has the new time and the address |

- The candidate already got the email for an online interview when the time was set. Send `send_email: true` with the change, so they get the address.
- `POST /candidate/voice-interview/open` gives 409 `in_person`. Show `message` instead of the interview page.

## Other effects

- **Moving people to an interview** can give 409 with `topic_not_found` or `discussion_too_long`. In a bulk action only that person fails.
- **Old interviews without a round:** results stay readable, and a started one can be finished. A new one cannot start (`not_open`).
- **Breaking changes:** the removed request fields, and consent version 4
- **Migration:** none
- **Settings:** no new ones, but these are now required for every voice interview: `RECORDING_ENABLED=true`, the `B2_*` bucket, LiveKit with Egress, and FFmpeg for the worker
