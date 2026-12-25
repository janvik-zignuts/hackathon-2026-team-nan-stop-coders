# In-person interview on three computers: backend plan

**Status: proposed.** Nothing in this file is implemented. Field, table and endpoint names are suggestions, unless a file is named as existing.

## 1. Decisions

| Topic | Decision |
|---|---|
| Devices | Exactly the three office computers. The candidate brings and uses no device |
| Sound out | Each computer plays only its own interviewer, through its own speaker |
| Sound in | One computer's microphone is live. The server refuses the other two |
| Shared memory | One agent process plays all three interviewers, as it does now. They share one history, so each knows every question and answer |
| Code | One room code, only for HR, to connect the three computers. The candidate never gets it |
| Email | HR can email a candidate while adding them, also without a campaign. In person: time and place only. Virtual: time and link |

A computer is called a **station** below.

## 2. Flow

1. HR creates the invitation with `place: "in_person"`, an address and a room name.
2. The candidate gets an email that says when and where to come. HR sees the room code in the panel.
3. From 30 minutes before the start (`EARLY_ARRIVAL`), HR's team opens the station page on each computer, types the code and picks a free interviewer.
4. Sound check: the candidate says one sentence. The server suggests the best microphone, and HR can change it.
5. The candidate reads and accepts the consent on the microphone computer.
6. HR presses Start. Only now is the session created and the credit used, as `join()` does today for a virtual interview.
7. The three computers join one LiveKit room, and the interview runs.

## 3. Microphone: one input, and what happens when several arrive

### How the server guarantees one input

- All three stations subscribe to the interviewers' audio.
- Only the chosen station gets `can_publish=True` with `can_publish_sources=["microphone"]`. The others get `can_publish=False`, so LiveKit refuses their sound even if the page has a bug.
- The database allows one microphone per invitation, with a partial unique index.
- The agent listens to one participant only. It never mixes microphones.

### How the best microphone is found

During the sound check, all three pages measure the same sentence for about 5 seconds, locally. Each sends two numbers: speech level and background level. No audio is sent.

The server picks the largest difference between the two. If the values are missing or within 3 dB, it picks the middle computer (the second interviewer in the list). HR's own choice always wins.

This is a suggestion before the interview. The microphone never moves by itself between sentences, because that would cut words.

### Cases

| Case | What the backend does |
|---|---|
| Two or three computers send sound | Only the chosen one is accepted by LiveKit. The rest never reach speech recognition or the recording |
| The same station is open in two tabs | Same LiveKit identity, so the newer one replaces the older |
| A second computer picks a taken interviewer | `409 role_taken`. HR can disconnect the first one |
| The chosen microphone is muted | The existing muted reminder is used. No switch |
| The microphone stops, but its computer is still connected | After 10 seconds the next best microphone is chosen. The interviewer asks the open question again |
| The microphone's computer disconnects | The interview and the timer pause. If it is not back in 10 seconds, another microphone is chosen. The interview still waits for the missing interviewer (section 7) |
| HR changes the microphone during the call | Done only while nobody speaks, otherwise after the current turn |
| No microphone works | The interview stays paused, and HR sees the reason |

### Echo

The browser removes only the sound of its own computer. The microphone would still hear the other two speakers, and the agent could take its own words for an answer.

So for `in_person` the agent does not listen while an interviewer speaks:

- Set `interruption.enabled` to `False` in `create_session()`. LiveKit's `discard_audio_if_uninterruptible` is on by default, and then gives speech recognition silence during that time.
- Keep ignoring sound for a short tail after each sentence. Start with 400 ms and tune it on real computers.
- Result: the candidate cannot interrupt an interviewer by voice. The End button still works.

## 4. Database

One migration after the current head `e6f1b3d8a524`. It only adds columns and one table.

### `interview_invitation`: new columns

| Column | Type | Note |
|---|---|---|
| `place` | `varchar(20)`, default `'virtual'` | `virtual` / `in_person`, with a check constraint |
| `address` | `varchar(500)`, default `''` | Required for `in_person` |
| `room_name` | `varchar(100)`, default `''` | Optional |
| `code_version` | `integer`, nullable | See "Reading the code again". Empty for old invitations |

### New table `interview_station`

| Column | Type | Note |
|---|---|---|
| `id` | `varchar(36)` | Primary key |
| `invitation_id` | `varchar(36)`, foreign key | Which interview |
| `role` | `varchar(20)` | A value of `InterviewerRole`: `hr`, `domain`, `manager`, `technical` or `culture` |
| `last_seen_at` | timestamp with timezone | Ready means seen in the last 10 seconds |
| `speech_db`, `noise_db` | `numeric(5,1)`, nullable | Sound check |
| `has_microphone` | `boolean`, default false | The one live microphone |
| `covered_by` | `varchar(20)`, nullable | Another station speaks for this one |
| `disconnected_at` | timestamp with timezone, nullable | HR removed it |
| audit columns | | The usual six |

Partial unique indexes, where `disconnected_at IS NULL AND deleted_at IS NULL`:

- `(invitation_id, role)`
- `(invitation_id)` where `has_microphone` is also true

**Bind a station to the role, not to `agent_id`.** `build_plan()` creates new agent IDs for each session, so none exist while the computers are being set up.

Without a campaign the panel is `hr`, `domain` and `manager`. In a campaign HR chooses the interviewers, so the number and roles can differ. Use the result of `load_personas()` as the list of stations. Refuse an in-person invitation with more than three interviewers (`409 too_many_interviewers`).

### Reading the code again

Today only a hash is saved and the code is shown once. HR needs it again on the interview day. For virtual interviews, the email job needs the link later.

Derive it instead of saving it:

- Code: keyed hash (HMAC with `SECRET_KEY`) of the invitation ID and `code_version`, written with the existing `CODE_ALPHABET`. If the code is already in use, raise `code_version` and try again.
- Link token: the same way, with a different prefix.
- `code_hash` and `token_hash` stay as they are, so opening an invitation does not change.

No readable code is stored, and no package is needed. Invitations made before this change keep working, but their code cannot be shown again.

The code keeps its 6 letters and digits, for example `K7M2QP`. A code of 6 digits is far easier to guess.

## 5. APIs

All answers use the shared `status_code`, `message` and `data` format. The tables show `data`.

### Hiring team (needs `candidates.update`)

| Method and path | Purpose |
|---|---|
| `POST /applications/{id}/voice-invitation` | **Existing.** New optional fields: `place`, `address`, `room_name`, `send_email` |
| `GET /applications/{id}/voice-invitation` | **Existing.** Also returns `place`, `address`, `room_name`, and `code` for `in_person` |
| `GET /applications/{id}/interview-stations` | Status of every station. The page asks every 3 seconds |
| `POST /applications/{id}/interview-stations/microphone` | Choose the microphone: `{"role": "domain"}` |
| `POST /applications/{id}/interview-stations/{role}/disconnect` | Remove a computer, so another one can take the role |
| `POST /applications/{id}/interview-stations/{role}/cover` | Let another computer speak for a lost one: `{"by_role": "hr"}` |
| `POST /applications/{id}/interview-stations/start` | Create the session, use one credit and send the agent |

`GET /voice-invitation` needs only read permission today. Return `code` only to people who also have `candidates.update`.

Create an in-person invitation:

```json
{
  "place": "in_person",
  "address": "Sahyog Infotech, 4th floor, Ashram Road, Ahmedabad",
  "room_name": "Room 2",
  "starts_at": "2026-12-29T10:30:00+05:30",
  "ends_at": "2026-12-29T12:30:00+05:30",
  "time_zone": "Asia/Kolkata",
  "minutes": 30,
  "send_email": true
}
```

In a campaign, leave out `starts_at`, `ends_at` and `minutes`. The interview time of the campaign is used, as today.

Status of the stations:

```json
{
  "state": "setup",
  "is_ready": false,
  "waiting_for": ["manager", "consent"],
  "stations": [
    {"role": "hr", "name": "Anaya", "is_connected": true, "speech_db": -31.0, "noise_db": -58.0, "has_microphone": false, "covered_by": null},
    {"role": "domain", "name": "Kabir", "is_connected": true, "speech_db": -24.5, "noise_db": -57.0, "has_microphone": true, "covered_by": null},
    {"role": "manager", "name": "Ritu", "is_connected": false, "speech_db": null, "noise_db": null, "has_microphone": false, "covered_by": null}
  ],
  "suggested_microphone": "domain"
}
```

`state` is `setup`, `live`, `paused` or `finished`.

### The computers (no login)

| Method and path | Purpose |
|---|---|
| `POST /public/interview-stations/open` | `{"code"}` returns the candidate's first name, job, time and the free interviewers |
| `POST /public/interview-stations/claim` | `{"code", "role"}` takes the interviewer and sets an `httponly` station cookie |
| `POST /interview-station/heartbeat` | Every 3 seconds during setup. Returns the state, the consent text and whether this is the microphone |
| `POST /interview-station/sound-check` | `{"speech_db", "noise_db"}` |
| `POST /interview-station/consent` | Microphone station only. Same fields as `POST /candidate/voice-interview/consent` |
| `POST /interview-station/token` | After Start: LiveKit address and token. Also used to connect again |

### Refusals

Business refusals use `VoiceConflictError`, with the reason in `data`.

| Status | Reason | When |
|---|---|---|
| 404 | `not_found`, `revoked`, `expired` | The code does not work. Same `InvitationNotValidError` as today |
| 409 | `too_early` | More than 30 minutes before the start |
| 409 | `not_in_person` | The code belongs to a virtual interview |
| 409 | `role_taken` | Another computer has this interviewer |
| 409 | `too_many_interviewers` | The interview has more than three interviewers |
| 409 | `stations_missing` | Start before all computers are ready |
| 409 | `microphone_needed` | Start without a chosen microphone |
| 409 | `consent_needed` | Start before the candidate agreed |
| 409 | `no_credits` | No interview credit left |
| 429 | | Too many tries |

### Security

- Reuse `limit_requests` on `open` and `claim`.
- Only HR has the code. HR also sees every connected computer, can disconnect it, and is the only one who can start.
- The virtual entry `POST /public/interview-invitations/open` must refuse an in-person code. Otherwise an in-person interview could start on one screen by mistake.
- After Start, `claim` works only for a role that HR has disconnected.
- The station cookie holds the station ID. It stops working when the station is disconnected or the invitation is withdrawn.

## 6. LiveKit

| Existing code | Change |
|---|---|
| `MAX_PARTICIPANTS = 4` in `src/livekit/constants.py` | 8 for in-person rooms: 3 stations, agent, recorder, 3 spare |
| `create_join_token()` in `src/livekit/client.py` | Leave it for candidates. Add `create_station_token()`: listen, send data, and the microphone only for the chosen station |
| | Add `set_microphone(room, identity, is_on)`, using LiveKit's `update_participant` to change permission and attributes during a call |

- Identity: `station-{session_id}-{role}`.
- Attributes, set only by the server: `verviq.station_role`, `verviq.microphone`. Stations keep `can_update_own_metadata=False`, so they cannot change them.
- When the microphone moves, take the permission from the old station first, and then give it to the new one.
- A page plays the agent's sound when `verviq.role_type` is its own role, or one it covers. The names differ for one role: `domain` in the API is `domain_expert` in the room (`ROLE_TYPES` in `src/interview_plans/service.py`).

## 7. Voice agent

| Existing code | Change |
|---|---|
| `LivePlan` in `voice_agent/contract.py` | Add optional `place`, default `virtual`, and the list of station roles |
| `_wait_for_candidate()` in `voice_agent/main.py` | It waits for `candidate-{id}`. For `in_person`, wait for all stations |
| `start_session()` | Pass `participant_identity` in `RoomOptions`. Without it LiveKit takes the first person who joins, which could be a station without a microphone. This is safer for virtual interviews too |
| `_follow_candidate()` | It follows one fixed identity. For `in_person`, follow the current microphone station, and watch all stations for presence |
| Microphone change | When the `verviq.microphone` attribute moves, call `session.room_io.set_participant(new_identity)`, then ask the open question again |
| `PageEvents` in `voice_agent/room.py` | It accepts one sender. For `in_person`, accept ready and chat from any station; pause, resume and end only from the microphone station |
| `_follow_page()` | Ignore hidden-page events. Stations are office computers |
| `_hand_off()` in `voice_agent/runner.py` | After the speaker attribute is set, wait about 200 ms, so the right computer is already playing |
| `create_session()` | No interruption by voice (section 3) |

`json.dumps({"interview_id": ...})` is sent to the agent in two places: `join()` in `service.py`, and the recovery in `voice_interviews/tasks.py`. Both need the place, because the agent waits for people before it reads the plan.

**A computer disconnects:** the agent pauses at once, and the timer stops. It goes on when the computer is back or HR covers it. Keep this wait separate from the candidate's own pause time, so a technical problem does not use it up. After 10 minutes the interview ends as a technical failure, not as "candidate left".

**Agent restart:** the checkpoint already holds the conversation. The microphone is read from the participants' attributes, so it needs no checkpoint.

**New internal endpoint:** `POST /internal/interviews/{id}/microphone`, with the service token and `epoch`. The agent calls it when the microphone has been gone for 10 seconds. The backend chooses the next one.

**Recording:** no new pipeline. The room recording already has every interviewer and the one microphone. Turn `video` into `audio` for `in_person`, because there is no camera.

**Consent text:** `build_consent_notice()` mentions leaving the page and sharing a screen. In person needs its own wording, and a new `CONSENT_VERSION` if the shared text changes.

## 8. Email for candidates without a campaign

### What stops it today

| Place | Problem |
|---|---|
| `_render()` in `src/messages/service.py` | Raises `NoCampaignError` without a campaign |
| `send_message()` in `src/messages/tasks.py` | Joins `Campaign`, so the message is never found and the job fails |
| `MessageRead.campaign_id` in `src/messages/schemas.py` | Must be a string. One message without a campaign would break the whole message list |
| `create_personal_link()` | Needs a campaign, so these emails cannot use the personal page link |

### Changes

1. Read the campaign with an outer join in both places. Without one, use the job title as the name.
2. Make `MessageRead.campaign_id` nullable.
3. Keep refusing templates with a personal link when there is no campaign.
4. Add three templates:

| Template | Contents |
|---|---|
| `added_direct` | The company added you for this job and will send the interview details |
| `voice_interview_virtual` | Time, link and code |
| `voice_interview_in_person` | Date, time, address and room. No code and no link. Says that no device is needed |

5. Save `{{interview_link}}` and `{{interview_code}}` in the message, never the real values. The email job fills them in from the current invitation. This is how `{{personal_link}}` works today.
6. The email job must skip an invitation that was withdrawn before the email went out.

### What campaign emails do today

`INTERVIEW_INVITE` and `NEW_TIME` go out when HR sets the interview time with `notify`. They hold the time and the link to the personal page, not the voice interview link.

- **Virtual:** the voice interview link reaches nobody by email yet. Send `voice_interview_virtual` from the invitation, for campaign candidates too.
- **In person:** these two emails tell the candidate to join online, so they must not go out. Send `voice_interview_in_person` instead. While an in-person invitation is active, the personal page must also refuse to start the interview step.

### While adding a candidate

`POST /candidates` gets two optional fields. Without them, it works as today.

| Field | Type | Meaning |
|---|---|---|
| `send_email` | boolean, default `false` | Email the candidate now |
| `interview` | the invitation fields from section 5, or `null` | Schedule in the same step |

| `send_email` | `interview` | Result |
|---|---|---|
| false | null | Added, no email |
| true | null | Added, `added_direct` email |
| true | given | Added and scheduled, one email: time and place, or time and link |
| false | given | Added and scheduled, no email. HR tells the candidate |

- Everything is saved in one transaction. If scheduling is refused, the candidate is not added either, and HR sees why.
- `create_invitation()` commits by itself today. Move its work into a helper that does not commit, and use it from both places.
- Use `dedupe_key` with the invitation ID, so a double click sends one email.
- HR can send the email later or again: `POST /applications/{id}/voice-invitation/email`.
- Adding many people at once (`/candidates/bulk` and imports) stays without email in this version.
- Without `EMAIL_API_KEY` and `EMAIL_SENDER_ADDRESS`, the message is saved as `simulated` and nothing is sent.

## 9. Order and effort

Hours assume AI-assisted development.

| Step | Work | Effort |
|---|---|---|
| 1 | Email without a campaign, `send_email` and `interview` on `POST /candidates` | 5h |
| 2 | Migration, invitation fields, readable code | 4h |
| 3 | Station APIs: open, claim, heartbeat, sound check, consent, start, cover | 8h |
| 4 | LiveKit tokens, room size, moving the microphone | 3h |
| 5 | Voice agent changes | 8h |
| 6 | Live contract, OpenAPI and integration note | 2h |
| 7 | Trial on three real computers, tuning the echo tail and sound check | 4h |
| | **Total** | **34h** |

The virtual email of step 1 needs the readable link of step 2, so do that part first. The in-person email needs only the new `place` fields.

Deploy the voice agent before the API. The live contract refuses unknown fields, so an old agent cannot read a plan with `place`.

No new package, service or environment variable is needed.

## 10. What the frontend needs to know

No frontend file was changed for this plan.

- The candidate's own device is gone. The designed screens "candidate types the code", "waiting for the computers" and "candidate's device in the interview" no longer fit. The designed email must lose its code and the line about bringing a phone or laptop. Consent, captions and typed answers move to the computers.
- The room code has letters and digits, so the field must accept both. The current designs show 6 digits.
- Each station plays sound only for its own interviewer.
- The sound check measures locally and sends two numbers.

## 11. Must be tried on real computers

- Whether 400 ms is enough against echo from the other two speakers
- Whether 200 ms is enough before a handover, so no first word is lost
- Whether the 3 dB rule picks the microphone a person would pick
- Speech recognition quality when the candidate turns to another computer
