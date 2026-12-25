# Voice interviews: change 03, in-person interviews and invitation emails

- **Date:** 2026-12-26
- **Status:** the backend is implemented on `feat/api-physical-interview`. It has not been run, tested, committed, merged or deployed. No frontend file was changed
- **Verification:** contracts read from the code and the generated OpenAPI schema. No request was sent
- **Changes:** [initial note](2026-12-25-voice-interview-initial.md), [change 01](2026-12-26-voice-interview-change-01.md), [change 02](2026-12-26-voice-interview-change-02.md)
- **See also:** [adding a candidate with an interview](2026-12-26-direct-candidates-change-02.md), [live contract](../../verviq-live-interview-contract.md)

This is the complete guide for the frontend and its design. All names, times and IDs in the examples are made up.

| You build | Read |
|---|---|
| Any screen | 1 to 3 |
| The invitation form and card | 4 and 5 |
| The team's control page | 6 |
| The page on each computer | 7 to 9 |
| Candidate page, messages, adding a candidate | 10 to 12 |
| Check before you finish | 13 to 16 |

## 1. What is new

An AI interview has a `place`:

| | `virtual` (as before) | `in_person` (new) |
|---|---|---|
| Where | The candidate's own device | The company's computers, one for each AI interviewer, at most 3 |
| Who has the code | The candidate, with a link | Only the team. The candidate never gets a code or a link |
| Consent | On the candidate's device | On the company computer that has the microphone |
| Who starts | The candidate, by joining | A team member presses Start |
| Camera checks, group discussion, video | Possible | Not possible |

```text
Team                       Company computers               Candidate
----                       -----------------               ---------
Create invitation  ------------------------------------->  Email with time and place
Read the 6-character code
                           Type the code (from 30 min before)
                           Choose an interviewer
                           Heartbeat every 3 s
                           Sound check
Choose the microphone  ->  Microphone computer shows the notice  ->  Accepts it
Press Start (from the start time)
                           Get a token, join the LiveKit room  <->  Talks
Watch, move the microphone, cover a lost computer
                           Finished
```

## 2. Rules for every request

**Base path:** `/api/v1`. The frontend's `api` client adds it, so the paths below leave it out.

**Headers you send**

| Header | When | Who sets it |
|---|---|---|
| `Content-Type: application/json` | Every request with a body | `api` client |
| `Origin` | Every `POST`, `PUT`, `PATCH`, `DELETE`. Must be an address in `CORS_ORIGINS`, otherwise 403 | The browser. Code cannot set it |
| `Cookie` | Always | The browser. For a different origin, `credentials: "include"` is needed |

There is no `Authorization`, CSRF, organisation or idempotency header. The organisation comes from the login.

**Headers you receive**

| Header | Where |
|---|---|
| `Set-Cookie: interview_station` | `POST /public/interview-stations/claim`. `HttpOnly`, `SameSite=Lax`, 24 hours, path `/api/v1` |
| `Cache-Control: no-store` | `GET …/voice-invitation`, `GET …/voice-invitation/link`, `POST /interview-station/token` |

A 429 has no `Retry-After` header.

**Cookies**

| Cookie | Identifies | Used by |
|---|---|---|
| Login cookies | Team member | `/applications/…`, `/candidates`, `/messages` |
| `interview_station` | One company computer | `/interview-station/…` |
| `voice_interview` | Candidate in a virtual interview | `/candidate/voice-interview…` |
| Candidate cookie | Candidate on their personal page | `/candidate/…` |

**Every answer** has the same shape. `message` can be shown to users.

```json
{"status_code": 200, "message": "Microphone chosen.", "data": {}}
```

**Errors**

| Status | `data` | What to do |
|---|---|---|
| 401 | `{}` | Team: log in again. Computer: see section 8 |
| 403 | `{}` | Permission missing, or wrong origin. Hide the action |
| 404 | `{}` or `{"reason": "…"}` | Not found, or it belongs to another organisation |
| 409 | `{"reason": "…"}`, sometimes `{}` | Not possible now. Show `message`, decide by `reason` |
| 422 | `{"errors": [{"field": "body.minutes", "error": "…"}]}` | Show at the field. `field` is only `body` for a rule about several fields |
| 429 | `{}` | Too many tries from this network in an hour. Ask to wait |
| 500 | `{"correlation_id": "…"}` | General error with a Retry button |
| 503 | `{}` | The voice service is not available. Offer Retry |

`reason` is stable. Never compare `message`. Treat an unknown `reason` as a general refusal and show `message`.

**Values:** IDs are UUID strings. Times are ISO 8601. Send them with a timezone (`2026-12-29T10:30:00+05:30` or `Z`); without one you get 422. Show them in `time_zone`.

**Lists and filters:** only `GET /messages` has filters and pages (section 11). No other endpoint in this guide has query parameters.

### Change the API client first

`src/lib/api/client.ts` treats a 401 as an expired team login, except for `/candidate/` and `/public/`. The computers use `/interview-station/`, so add it:

```ts
const NOT_TEAM = /^\/(candidate|public|interview-station)\//;
```

Without this, a disconnected computer calls `/auth/refresh`. If a team member is logged in on that computer, the request is also repeated.

## 3. Types

```ts
export type InterviewPlace = 'virtual' | 'in_person';
export type InterviewerRole = 'hr' | 'domain' | 'manager' | 'technical' | 'culture';
export type RecordingMode = 'off' | 'audio' | 'video';
export type InvitationState = 'upcoming' | 'open' | 'running' | 'stopped' | 'finished';
export type LinkUnavailableReason = 'none' | 'closed' | 'not_recoverable' | 'in_person';
export type StationState = 'setup' | 'live' | 'paused' | 'finished';
/** Roles without a computer, then the two others. */
export type WaitingFor = InterviewerRole | 'microphone' | 'consent';

export type InvitationQuestion = {
  text: string; // 1 to 1000
  skill: string; // up to 120, '' for none
  asked_by: InterviewerRole;
  is_practical: boolean;
};

export type InvitationDetails = {
  place?: InterviewPlace;
  address?: string;
  room_name?: string;
  starts_at?: string | null;
  ends_at?: string | null;
  time_zone?: string;
  minutes?: number | null;
  recording_mode?: RecordingMode;
  questions?: (Pick<InvitationQuestion, 'text'> & Partial<InvitationQuestion>)[];
  group_discussion?: {
    choice?: 'use_round' | 'off' | 'custom';
    setup?: DiscussionSetup | null; // see the group discussion note
    topic_id?: string | null;
    topic?: string;
    brief?: string;
  };
  proctoring?: { is_enabled: boolean; settings?: ProctoringSettings | null } | null; // see the proctoring note
};
export type InvitationCreate = InvitationDetails & { send_email?: boolean };

export type Invitation = {
  id: string;
  state: InvitationState;
  place: InterviewPlace;
  address: string; // '' for virtual
  room_name: string;
  code: string | null; // only in person, and only with candidates.update
  starts_at: string;
  ends_at: string;
  time_zone: string;
  minutes: number;
  recording_mode: RecordingMode;
  questions: InvitationQuestion[];
  group_discussion: DiscussionSetup | null;
  proctoring: { is_enabled: boolean; settings: ProctoringSettings | null } | null;
  consented_at: string | null;
  is_no_show: boolean;
};
export type InvitationCreated = {
  invitation: Invitation;
  url: string; // '' in person
  code: string;
  email_queued: boolean;
};

export type StationRead = {
  role: InterviewerRole;
  name: string;
  is_connected: boolean;
  speech_db: number | null;
  noise_db: number | null;
  has_microphone: boolean;
  covered_by: InterviewerRole | null;
};
export type StationsRead = {
  state: StationState;
  is_ready: boolean;
  waiting_for: WaitingFor[];
  stations: StationRead[]; // one for each interviewer, also when not connected
  suggested_microphone: InterviewerRole | null;
};

export type StationIntro = {
  first_name: string;
  job_title: string;
  starts_at: string;
  ends_at: string;
  time_zone: string;
  interviewers: { role: InterviewerRole; name: string; is_free: boolean }[];
};
export type Notice = {
  title: string;
  version: number;
  sections: { heading: string; items: string[] }[];
};
export type StationConsent = {
  is_needed: boolean;
  version: number;
  notice: Notice;
  data_notice: Notice | null;
  monitoring_notice: Notice | null;
  proctoring_notice: Notice | null; // always null in person
};
export type StationStatus = {
  role: InterviewerRole;
  name: string;
  first_name: string;
  job_title: string;
  state: StationState;
  waiting_for: WaitingFor[];
  is_microphone: boolean;
  plays: InterviewerRole[];
  consent: StationConsent | null;
  server_now: string;
};
export type StationToken = { session_id: string; url: string; token: string };
```

## 4. The invitation API (team login)

OpenAPI tag: voice interviews. `{id}` is the application ID.

| Method and path | Operation ID | Permission |
|---|---|---|
| `POST /applications/{id}/voice-invitation` | `create_voice_invitation` | `candidates.update` |
| `GET /applications/{id}/voice-invitation` | `get_voice_invitation` | `candidates.read`, or `candidates.review` for assigned campaigns |
| `GET /applications/{id}/voice-invitation/link` | `get_voice_invitation_link` | `candidates.update` |
| `POST /applications/{id}/voice-invitation/email` (new) | `email_voice_invitation` | `candidates.update` |
| `POST /applications/{id}/voice-invitation/revoke` | `revoke_voice_invitation` | `candidates.update` |

The candidate profile now shows its "Send the interview" area with `candidates.invite`. These endpoints check `candidates.update`, so use that one.

### 4.1 Create: `POST …/voice-invitation`

| Field | Type | Default | Rule |
|---|---|---|---|
| `place` | `virtual`, `in_person` | `virtual` | **New** |
| `address` | text, up to 500 | `""` | **New.** Required in person, refused for virtual |
| `room_name` | text, up to 100 | `""` | **New.** Optional in person, refused for virtual |
| `send_email` | boolean | `false` | **New.** Email the candidate now |
| `starts_at`, `ends_at` | time or null | null | Both or neither. Without a campaign: required. In a campaign: leave them out |
| `time_zone` | IANA name | `Asia/Kolkata` | |
| `minutes` | 5 to 90 or null | null | Without a campaign; null means 30. In a campaign: leave it out |
| `recording_mode` | `off`, `audio`, `video` | `audio` | In person, `video` is saved as `audio` |
| `questions` | up to 10 | `[]` | `text` 1 to 1000; `skill` up to 120, a skill of the job; `asked_by` default `domain`; `is_practical` default false |
| `group_discussion` | object | `{"choice": "use_round"}` | In person: must end up off |
| `proctoring` | object or null | null | In person: null or `{"is_enabled": false}` |

In person, without a campaign:

```json
{
  "place": "in_person",
  "address": "4th floor, Ashram Road, Ahmedabad",
  "room_name": "Room 2",
  "starts_at": "2026-12-29T10:30:00+05:30",
  "ends_at": "2026-12-29T12:30:00+05:30",
  "time_zone": "Asia/Kolkata",
  "minutes": 30,
  "recording_mode": "audio",
  "questions": [{"text": "Tell us about your last project.", "asked_by": "hr"}],
  "send_email": true
}
```

In person, in a campaign:

```json
{
  "place": "in_person",
  "address": "4th floor, Ashram Road, Ahmedabad",
  "room_name": "Room 2",
  "group_discussion": {"choice": "off"},
  "send_email": true
}
```

Answer, 200:

```json
{
  "status_code": 200,
  "message": "Interview invitation created. Share the link or the code.",
  "data": {
    "invitation": {
      "id": "8c1f0f0e-3f0b-4a57-9c2e-1d2f3a4b5c6d",
      "state": "upcoming",
      "place": "in_person",
      "address": "4th floor, Ashram Road, Ahmedabad",
      "room_name": "Room 2",
      "code": "K7M2QP",
      "starts_at": "2026-12-29T05:00:00Z",
      "ends_at": "2026-12-29T07:00:00Z",
      "time_zone": "Asia/Kolkata",
      "minutes": 30,
      "recording_mode": "audio",
      "questions": [
        {"text": "Tell us about your last project.", "skill": "", "asked_by": "hr", "is_practical": false}
      ],
      "group_discussion": null,
      "proctoring": {"is_enabled": false, "settings": {"detectors": {"multiple_people": true, "phones": true, "laptops": true, "no_face": true, "face_not_visible": true, "head_turn": true, "gaze": true, "low_light": true}, "is_camera_required": true, "sensitivity": "medium", "is_scan_required": false, "scan_seconds": 20, "show_warnings": true, "snapshot_seconds": 60, "retention_days": 90}},
      "consented_at": null,
      "is_no_show": false
    },
    "url": "",
    "code": "K7M2QP",
    "email_queued": true
  }
}
```

`proctoring.settings` is filled even when the checks are off: only `is_enabled` counts.

For in person, write your own success text: this `message` speaks of a link.

For virtual, `url` holds the link, the outer `code` holds the code, and `invitation.code` is null.

**Creating again replaces the invitation.** The old link and code stop, and computers that were connected get a 401. There is no endpoint to edit an invitation: to change the address, time or place, create it again. Ask for confirmation first.

422 examples: `address` missing (`field: "body"`), only one of the two times, unknown timezone, time without a timezone, `minutes` out of range.

| 409 `reason` | Meaning | Where to show it |
|---|---|---|
| `closed` | The application is closed | Form |
| `running` | The interview is going on | Form |
| `text_only` | This interview is answered in writing | Form |
| `no_step`, `wrong_stage` | No AI interview in this campaign, or the candidate is in another stage | Form |
| `time_needed` | Campaign: offer an interview time first | Link to the time screen |
| `own_time` | Campaign: times or minutes were sent | Leave them out |
| `times_required` | No campaign: times are missing | Times |
| `wrong_order`, `too_long` | End before start or in the past; more than 60 days | Times |
| `no_skills` | The job has no skills | Link to the job |
| `unknown_skill` | A question has a skill the job does not have | Question |
| `topic_needed`, `topic_not_found`, `discussion_too_long` | About the group discussion | Discussion |
| `own_proctoring` | Camera checks are set in the interview round | Camera checks |
| `too_many_interviewers` (new) | In person with more than 3 interviewers | Place |
| `discussion_not_possible` (new) | In person with a group discussion. Send `choice: "off"` | Discussion |
| `proctoring_not_possible` (new) | In person with camera checks | Camera checks |

**A campaign round with a group discussion:** `use_round` is the default, so an in-person invitation is refused. Tell the user that the discussion is left out for this person, then send `{"choice": "off"}`.

### 4.2 Read: `GET …/voice-invitation`

`data` is `{"invitation": null}`, or `{"invitation": {…}}` as above.

- `code` is null for virtual interviews, for people without `candidates.update`, and when the server can no longer read it. In the last case, create a new invitation.
- Do not save the code in local storage or in a URL.

### 4.3 Link: `GET …/voice-invitation/link`

```json
{"status_code": 200, "message": "Interview link checked successfully.", "data": {"link": null, "unavailable_reason": "in_person"}}
```

For virtual: `{"link": {"url": "…", "code": "…"}, "unavailable_reason": null}`. New value: `in_person`. Do not call this endpoint for an in-person invitation.

### 4.4 Email: `POST …/voice-invitation/email`

No body. Sends the current invitation for the first time or again.

```json
{"status_code": 200, "message": "The email is on its way.", "data": {"email_queued": true}}
```

- `email_queued: false` with "This email was already sent a moment ago.": the same email was already requested in this minute. Show it as information, not as an error.
- "Queued" does not mean "delivered". The result is in `GET /messages`.
- 409: `no_invitation`, `time_passed`, `not_recoverable` (virtual only: create a new invitation).

### 4.5 Withdraw: `POST …/voice-invitation/revoke`

No body. `data` is `{}`. 404 when there is no invitation, 409 `running` during the interview. No email is sent to the candidate, so remind the user to tell them.

### 4.6 The time of a campaign interview

`PUT /applications/{id}/interview-window` has not changed: `{starts_at, ends_at, time_zone, notify, message}`, with `notify` true by default. Order for in person:

1. `PUT …/interview-window` with `"notify": false`. Otherwise the candidate gets the email for an online interview, with a link.
2. `POST …/voice-invitation` with `place: "in_person"` and `send_email: true`.

When the time changes later, `notify: true` is right: the candidate then gets the in-person text.

## 5. Design: invitation form and card

**Form**

- First choice: "Online" or "At our office". Default: online.
- "At our office" shows address (required) and room (optional). It hides camera checks, group discussion and video recording.
- Times and minutes only without a campaign. In a campaign, show the saved time as text with a link to change it.
- Checkbox "Email the candidate now". When it is off, say: "You need to tell the candidate yourself."
- When the user switches back to "Online", send `address` and `room_name` empty or not at all.

**Card**

| State | In person shows | Actions |
|---|---|---|
| None | "No interview yet" | Create |
| `upcoming` | Time, address, room, code | Set up the computers, Send email, Change, Withdraw |
| `open` | The same | The same |
| `running` | "The interview is going on" | Open the control page |
| `stopped` | "Stopped because of a problem. Decide what happens next" | Let the candidate continue, or end (existing attempt actions) |
| `finished` | "Finished" | Open the report |
| `finished` with `is_no_show: true` | "Nobody joined" | Create a new invitation |

- When the time passes and nobody joined, `state` becomes `finished` at once and `is_no_show` follows a little later. Do not promise a report until there is one.
- `code: null` in person without permission: "Ask a recruiter for the code."
- Show the code large and with spaces between groups (`K7M 2QP`). Label: "Only for our computers. Do not send it to the candidate."
- Read the card again every 30 to 60 seconds, or when the window gets focus. There is no push message.

## 6. The team's control page

OpenAPI tag: in-person interview. All need `candidates.update`. Base: `/applications/{id}/interview-stations`.

| Method and path | Operation ID | Body |
|---|---|---|
| `GET` | `get_interview_stations` | |
| `POST /microphone` | `choose_interview_microphone` | `{"role": "domain"}` |
| `POST /{role}/disconnect` | `disconnect_interview_station` | |
| `POST /{role}/cover` | `cover_interview_station` | `{"by_role": "hr"}` or `{"by_role": null}` |
| `POST /start` | `start_in_person_interview` | |

`{role}` in a path is a value of `InterviewerRole`; anything else is 422.

All except Start answer with the whole current state, so put it into the cache at once:

```json
{
  "status_code": 200,
  "message": "Computers fetched successfully.",
  "data": {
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
}
```

**Polling:** `GET` every 3 seconds while the page is visible. Stop at `finished`, on 403 and 404. Keep the last data on the screen when one request fails.

409 for all of them: `no_invitation`, `not_in_person`, `too_many_interviewers` (the round got more than 3 interviewers later).

### 6.1 Fields

| Field | Meaning |
|---|---|
| `state` | `setup`: before Start. `live`: running. `paused`: a computer or the microphone is missing. `finished`: over, **or stopped, or the time has passed** |
| `waiting_for` | What is missing: roles, then `microphone`, `consent`. Empty when finished |
| `is_ready` | Everything is there. **It does not look at the clock or the credits**, so Start can still be refused |
| `is_connected` | The computer called within the last 10 seconds |
| `covered_by` | Another computer speaks for this interviewer. `is_connected` can be false and the interview still works |
| `suggested_microphone` | Best result of the sound check. When the difference is under 3 dB or a result is missing, the interviewer in the middle |

At `finished`, read `GET …/voice-invitation`: its `state` (`stopped` or `finished`) and `is_no_show` say which one it is. A pause that the candidate asked for is not in `state`; it stays `live`.

### 6.2 Microphone

- **The suggestion is never applied by itself.** The user must choose. Preselect the suggestion.
- In `setup` it changes at once: "Microphone chosen."
- During the call it changes when nobody is speaking: "The microphone moves as soon as nobody is speaking." The answer still has the old `has_microphone`. Show "Moving…" until a later `GET` shows the new one. After about 30 seconds, let the user try again.
- 409: `station_missing` (that computer is not connected), `unknown_role`, `finished`. 503: retry.
- During the call the system can also move the microphone by itself, when the old one is missing for 10 seconds.
- Consent belongs to the interview, not to the computer. If the microphone moves before consent, the notice moves too. After consent it does not come again.

### 6.3 Disconnect

- For a wrong choice, or a computer whose browser lost its cookie. The role becomes free, and that page gets a 401.
- It also removes the microphone, and ends every cover this computer was doing. During the call the interview pauses, so ask for confirmation.
- 409 `station_missing`: there is nothing to disconnect. Read again.
- 503: the change is already saved, only the live room did not get it. Read again, then retry if needed.

### 6.4 Cover

`POST /manager/cover` with `{"by_role": "hr"}`: the computer of `hr` also speaks for `manager`. `by_role` is required; null ends the cover.

- Works in setup and during the call, also for a computer that was never connected. So two computers are enough for three interviewers, and one is enough in an emergency.
- Offer only helpers that are connected, are not covered themselves, and are another role. Do not offer it for a role that covers someone else. Otherwise 409 `cover_not_possible`.
- A new computer can take a covered role while the old one is offline. That ends the cover.
- Also 409 `unknown_role`, `finished`. 503 as for disconnect.

### 6.5 Start

```json
{"status_code": 200, "message": "The interview is starting.", "data": {"session_id": "5b0f6b1e-8e0a-4a39-bb0d-6d0a4e0e7a11"}}
```

It uses one credit. Pressing it twice is safe: the second answer has the same session and uses no credit.

| 409 `reason` | What to show |
|---|---|
| `stations_missing` | Which computer is missing (`waiting_for`) |
| `microphone_needed` | Choose the microphone |
| `consent_needed` | The candidate must accept the notice |
| `too_early` | Possible from `starts_at`. Setup works 30 minutes earlier |
| `not_open` | The time is over, or the candidate is on hold |
| `no_credits` | Link to billing, when the user may open it |
| `stopped` | Let the candidate continue first |
| `finished` | Already finished |
| `text_only`, `started_in_writing` | This interview is answered in writing |
| `campaign_not_active`, `step_not_available`, `data_notice_needed`, `monitoring_notice_needed`, `interview_not_open`, `already_finished` | Show `message` |

503: no interviewer was sent. Press Start again.

### 6.6 Design: states of the page

| State | Show |
|---|---|
| Loading | Skeleton with three rows |
| `not_in_person` | "This interview is online", with a link back |
| `no_invitation` | "Create an invitation first" |
| Setup | Address of the computer page, code, list of computers, microphone choice, consent status, Start |
| Setup, ready, too early | Start disabled, "Possible from 10:30" |
| Starting | Busy button, "The interviewers are joining" |
| `live` | "Live", list of computers, change microphone, cover. Instead of Start, a small "Call the interviewers again" (section 9.5) |
| `paused` | Clear warning with the names from `waiting_for`, and two ways out: reconnect it, or cover it. Mention the limit of 10 minutes |
| Stopped | "Stopped because of a problem", with "Let the candidate continue" |
| `finished` | Link to the report |
| No permission | Page not available |
| Offline | Banner "Connection lost. Showing the last state" |

After "Let the candidate continue" (`POST /attempts/{attempt_id}/continue`), `state` is `setup` again. The team must press **Start again**. It uses no second credit.

**There is no "End the interview" button for the team in the API.** Only the computer with the microphone can end it. Do not design one.

### 6.7 The existing mock

`screenSetupView.tsx` and `/candidates/[candidateId]/computers` are a design without data. Differences to the API:

| In the mock | Change |
|---|---|
| Always three computers | 1 to 3, from `stations` |
| `codeMinutes`, "Works for the next … minutes" | The code works from 30 minutes before `starts_at` until the end |
| Digits only in the code | Letters and digits |
| "Test sound" on the team's page | Not possible from there. Put it on the computer's own page |
| "Check again" | Not needed, the page asks every 3 seconds |
| Listener preselected as computer 1 | Preselect `suggested_microphone`, and save with a button |
| No consent, cover, disconnect, pause | Add them |
| "Use one screen instead" | Creates a new virtual invitation, which stops the computers. Confirm first |

In `invitePanel.tsx`, "One screen with three avatars" becomes "Online" and "Three computers" becomes "At our office".

## 7. The computer page: API (no login)

OpenAPI tag: in-person interview. Suggested public route: `/station`, without the code in the URL.

| Step | Method and path | Operation ID | Cookie needed |
|---|---|---|---|
| 1 | `POST /public/interview-stations/open` | `open_interview_station` | No |
| 2 | `POST /public/interview-stations/claim` | `claim_interview_station` | No, it sets it |
| 3 | `POST /interview-station/heartbeat` | `send_station_heartbeat` | Yes |
| 4 | `POST /interview-station/sound-check` | `save_station_sound_check` | Yes |
| 5 | `POST /interview-station/consent` | `accept_station_consent` | Yes |
| 6 | `POST /interview-station/token` | `create_station_token` | Yes |

Steps 1 and 2 are limited to 60 requests each per hour for one network address. All computers of an office usually share one address, so never call them in a loop. The other steps have no such limit.

### 7.1 Open: `{"code": "K7M2QP"}`

Up to 20 characters. Capital letters, spaces and hyphens do not matter. A code never holds `0`, `O`, `1`, `I` or `L`.

```json
{
  "status_code": 200,
  "message": "Choose the interviewer for this computer.",
  "data": {
    "first_name": "Sana",
    "job_title": "Backend Developer",
    "starts_at": "2026-12-29T05:00:00Z",
    "ends_at": "2026-12-29T07:00:00Z",
    "time_zone": "Asia/Kolkata",
    "interviewers": [
      {"role": "hr", "name": "Anaya", "is_free": false},
      {"role": "domain", "name": "Kabir", "is_free": true},
      {"role": "manager", "name": "Ritu", "is_free": true}
    ]
  }
}
```

### 7.2 Claim: `{"code": "K7M2QP", "role": "domain"}`

`data` is `{}`, and the cookie is set. Then forget the code: do not store it.

Errors of both:

| Status | `reason` | Show |
|---|---|---|
| 404 | `not_found` | "Check the code" |
| 404 | `revoked` | "This invitation was withdrawn. Ask the team for the new code" |
| 404 | `expired` | "The time of this interview has passed" |
| 409 | `too_early` | "From 30 minutes before the interview". The answer has no time in it |
| 409 | `not_in_person` | The code belongs to an online interview |
| 409 | `finished` | This interview is over, or it stopped and waits for the team |
| 409 | `too_many_interviewers` | Ask the team |
| 409 | `role_taken` (claim only) | Somebody was faster. Load the list again with `open` |
| 409 | `unknown_role` (claim only) | The round changed. Load the list again |
| 401 | | The person or the company is not active any more |
| 429 | | "Too many tries. Please wait" |

### 7.3 Heartbeat: every 3 seconds, no body

**From the claim until the end, also during the interview.** Without it for 10 seconds, the computer counts as not connected.

```json
{
  "status_code": 200,
  "message": "Connected.",
  "data": {
    "role": "domain",
    "name": "Kabir",
    "first_name": "Sana",
    "job_title": "Backend Developer",
    "state": "setup",
    "waiting_for": ["consent"],
    "is_microphone": true,
    "plays": ["domain"],
    "consent": {
      "is_needed": true,
      "version": 3,
      "notice": {
        "title": "Before you start",
        "version": 3,
        "sections": [
          {
            "heading": "Who interviews you",
            "items": [
              "The interviewers are AI, not people.",
              "Each interviewer speaks through a computer in the room. One microphone listens to you while the interviewers are not speaking.",
              "Members of the hiring team may observe your interview live. They can't speak or interact.",
              "A person at the company reads the result and makes the decision."
            ]
          },
          {
            "heading": "What is saved",
            "items": [
              "A sound recording of the whole interview.",
              "What you and the interviewers say, as text.",
              "What you type on the computers in the room."
            ]
          },
          {
            "heading": "What is noticed",
            "items": [
              "Pauses, a muted microphone and lost connections of the computers are noted. They never change a mark."
            ]
          }
        ]
      },
      "data_notice": null,
      "monitoring_notice": null,
      "proctoring_notice": null
    },
    "server_now": "2026-12-29T04:50:00Z"
  }
}
```

- `consent` is only set on the computer with the microphone, and only while an agreement is missing. Show the texts from the API, never your own copy.
- `plays` is empty while another computer speaks for this one. It has several roles when this one covers others.
- Send the next heartbeat after the last one has ended, so slow requests do not pile up.

### 7.4 Sound check: `{"speech_db": -24.5, "noise_db": -57.0}`

Both required, numbers from -160 to 20. `data` is `{}`. Sending again replaces the result. Send no sound, only the two numbers.

How to measure:

1. Get the microphone with `echoCancellation: true`, `noiseSuppression: false`, `autoGainControl: false`. Automatic gain would make all computers look the same.
2. Use an `AnalyserNode` and `getFloatTimeDomainData`. Level: `20 * Math.log10(rms)`.
3. `noise_db`: about 2 seconds of silence. `speech_db`: about 5 seconds while the candidate reads a sentence from their chair.
4. Limit both to -160 to 20. Digital silence gives `-Infinity`, which becomes `null` in JSON and a 422.

The API does not start the check on all computers at the same moment. Give each page its own button, and use the same sentence and the same chair. The check is optional: Start does not need it.

### 7.5 Consent

```json
{"version": 3, "accepted": true, "monitoring_version": null}
```

- `version`: `consent.version`. `monitoring_version`: `consent.monitoring_notice.version`, or null when there is no such notice. Leave out `accept_proctoring`.
- Show `notice`, and `data_notice` and `monitoring_notice` when they are set. One checkbox and one button are enough.
- `data` is `{}`. Send a heartbeat right after it; `consent` is then null.
- 409 `not_microphone`: the microphone moved. Close the notice. 409 `consent_changed`, or a 409 without a reason: the text has a new version. Send a heartbeat and show it again.
- The candidate says no: there is no API call. Do not start; the team decides.

### 7.6 Token: no body

```json
{
  "status_code": 200,
  "message": "The interview room is ready.",
  "data": {
    "session_id": "5b0f6b1e-8e0a-4a39-bb0d-6d0a4e0e7a11",
    "url": "wss://example.livekit.cloud",
    "token": "<LiveKit token>"
  }
}
```

- Call it when `state` becomes `live` or `paused`, and **before every new join**. It is valid for 2 minutes. Keep it in memory only.
- 409 `not_started`: wait for the next heartbeat. 409 `finished`: show the end. 503: try again after a few seconds.

## 8. The computer page: design and states

| Screen | When | Content |
|---|---|---|
| Code | No cookie, or 401 | One field for 6 characters. Accepts letters, digits, spaces, hyphens, and paste |
| Choose interviewer | After `open` | Name and role; taken ones disabled with "Already connected" |
| Get ready | After `claim` | "Turn on sound and microphone" button, test sound, sound check |
| Notice | `consent` is set | The notice, for the candidate to read. Large text |
| Waiting | `setup`, nothing to do here | "Ready. Waiting for: Ritu's computer". Only names, no technical words |
| Joining | `live`, not in the room yet | "The interviewers are joining" |
| Speaks | This interviewer leads | Large face, voice bars, captions |
| Listens | Another interviewer leads | Quiet face looking to the side, captions, question |
| Covered | `plays` is empty | "This interviewer speaks on another computer" |
| Paused by a problem | `paused` | "One moment, please. A computer is reconnecting. Your time has stopped." |
| Paused by the candidate | Room event `interview.paused` | Resume button on the microphone computer |
| Reconnecting | Room or network lost | Banner; keep the last question on the screen |
| Finished | `finished` | "Thank you, Sana." No results |
| Removed | 401 | "This computer is not connected any more", then the code field |

Rules:

- **Ask for sound and microphone with one click on every computer**, not only on the one with the microphone. Browsers block sound without a click, and every computer can get the microphone later. Without the permission, the change would open a browser question in the middle of the interview.
- The microphone needs HTTPS or `localhost`.
- Show clearly which computer listens, for example "Kabir's computer hears you".
- Pause, Resume and End only on the microphone computer. End asks for confirmation.
- Typing an answer works on every computer.
- Keep the screen awake (`useWakeLock`), and offer full screen.
- The candidate reads from about one metre away: large text, no hover-only actions, captions always on.
- Do not show the team's words on this page, such as "role_taken" or "token".

**After a reload:** send a heartbeat first. 200: go on from `state`, without the code. 401: show the code field. The click for sound is needed again.

**401 at any time:** leave the LiveKit room, stop the microphone track, stop the heartbeat, show the code field.

**`finished` is not always the end.** When the interview stopped because of a problem, the heartbeat also says `finished`. After the team lets the candidate continue, it says `setup` again. So keep the heartbeat on the finished screen, and return to the waiting screen when the state changes.

## 9. In the LiveKit room

Use a new `StationRoom` component next to `RoomSection`. Many parts can be reused: `roomEvents.ts`, `useCaptions`, `useInterviewer`, `useMicrophoneSilence`, `useWakeLock`, `useChatDelivery`, `useVoiceLevel`.

**Participants**

| Identity | Who |
|---|---|
| `station-{session_id}-{role_type}` | A computer |
| The agent | One agent plays all interviewers, with one sound track |

**Two spellings.** `domain` in the API is `domain_expert` in the room. The other four are the same.

```ts
const toRoleType = (role: InterviewerRole) => (role === 'domain' ? 'domain_expert' : role);
```

**Attributes of a computer.** Only the server can change them.

| Attribute | Value |
|---|---|
| `verviq.station_role` | Its role type |
| `verviq.plays` | Role types with commas, such as `hr,manager`. Empty when covered |
| `verviq.microphone` | `on` or `off` |
| `verviq.microphone_wanted` | `on` while the microphone waits to move here |

**Attributes of the agent:** `verviq.role_type`, `verviq.display_name`, `verviq.agent_id`, `lk.agent.state` (`listening`, `thinking`, `speaking`), `verviq.recording` (`active` means recording), `verviq.ended`, `verviq.error` (a safe sentence).

### 9.1 Sound

Every computer receives the sound of all interviewers. Play it only when the agent's `verviq.role_type` is in this computer's `verviq.plays`; otherwise set the volume to 0.

- `RoomAudioRenderer` alone would play every interviewer on every computer. Control the volume yourself.
- Decide again on every `ParticipantAttributesChanged`, for the agent and for the own participant.
- Split `verviq.plays` at the commas and compare whole words.
- Use the room attribute, not `plays` of the heartbeat: it is up to 3 seconds older.

### 9.2 Microphone

- Publish only while the own `verviq.microphone` is `on`. LiveKit refuses the others.
- `off` to `on`: publish at once. `on` to `off`: unpublish and stop the track. Nobody clicks anything.
- The permission can arrive a moment after the attribute. When publishing is refused, try again on `ParticipantPermissionsChanged` or after one second.
- Settings for the call: `echoCancellation: true`, `noiseSuppression: true`, `autoGainControl: true`.
- To mute, **mute the track, never unpublish it**. After 10 seconds without a track, the system moves the microphone to another computer.
- Never publish a camera or a screen.
- The candidate cannot interrupt an interviewer by voice. Show "Listening" only when `lk.agent.state` is `listening`.

### 9.3 Messages: topic `verviq.events`, reliable

```json
{
  "v": 1,
  "id": "0d9c1a52-3c57-4a59-9b1c-5e2f7a8b9c0d",
  "interview_id": "5b0f6b1e-8e0a-4a39-bb0d-6d0a4e0e7a11",
  "type": "candidate.chat_message",
  "sender": "station-5b0f6b1e-8e0a-4a39-bb0d-6d0a4e0e7a11-domain_expert",
  "at": "2026-12-29T05:10:00Z",
  "seq": 0,
  "payload": {"text": "My answer", "is_code": false, "question_id": null}
}
```

`interview_id` is `session_id`. `writePageEvent` already builds this.

| You send | Payload | From |
|---|---|---|
| `candidate.ready` | `{}` | Every computer, after each join. The agent answers with the whole state |
| `candidate.chat_message` | `{text (1 to 10,000), is_code, question_id}` | Every computer. Repeat with the same `id` until `interview.chat_received` |
| `candidate.typing_changed` | `{is_typing}`, counts for 10 seconds | Every computer |
| `candidate.pause_requested`, `candidate.resume_requested`, `candidate.end_requested` | `{}` | Only the microphone computer; ignored from others |
| `candidate.visibility_changed` | | Do not send it, it is ignored |

One whole message must stay under about 14,000 bytes, as in `fitsInRoom`.

| You receive | Payload |
|---|---|
| `interview.state_changed` | `{phase, agent_id, display_name, role_type, question, is_recording, time_left_s, is_paused, pause_left_s}` |
| `interview.question_started` | `{question_id, number, agent_id, text, is_practical}` |
| `interview.question_completed` | `{question_id, status}` |
| `interview.agent_changed` | `{agent_id, display_name, role_type}` |
| `interview.chat_message` | `{message_id, agent_id, question_id, text, is_code}` |
| `interview.chat_received` | `{message_id}` |
| `interview.timer_sync` | `{time_left_s, is_paused, pause_left_s}`, every 10 seconds |
| `interview.recording_changed` | `{state}` |
| `interview.paused`, `interview.resumed` | `{reason, left_s}`, `{left_s}` |
| `interview.warning` | `{code, message_id?}`: `chat_limit`, `no_pause_left` |
| `interview.completed`, `interview.error` | `{reason}`, `{message}` |

All computers receive them. Ignore unknown types and accept events in any order. `interview.chat_received` can be about a message of another computer: ignore unknown IDs.

### 9.4 Captions and chat

- Captions come as text streams on `lk.transcription`, on all computers.
- **`useCaptions` needs a change.** It calls the candidate "You" only when the words come from the own participant. Here they come from the microphone computer, so the others would show them as "Interviewer". Treat every identity that starts with `station-` as the candidate.
- Typed text of one computer does not appear on the others. After a reload, earlier chat messages are not on the page any more, because there is no endpoint for them. The answers themselves are safe.

### 9.5 Times

| Event | Limit | Then |
|---|---|---|
| After Start, not all computers are in the room | 3 minutes | The interviewers leave the room. The interview has not begun, and the state can still say `live` (see below) |
| A computer or the microphone is lost | 10 minutes | The interview stops, the team decides |
| Microphone track is missing | 10 seconds | Another computer gets the microphone |
| Heartbeat is missing | 10 seconds | Shown as not connected |

**When no interviewer is in the room for one minute:** ask for a new token and join again. That sends the interviewers again. If it does not help, the team can press Start again: it sends them too, and uses no second credit. For this, keep a "Call the interviewers again" button (`POST …/start`) on the control page during `live` and `paused`.

While a computer is missing, the interview clock stops and no pause time is used. When all are back, the open question is asked again.

## 10. The candidate's own pages

| Request | New answer | Show |
|---|---|---|
| `POST /public/interview-invitations/open` with an in-person code | 404 `in_person` | "This interview takes place at the company. You do not need a code or a device." |
| `POST /candidate/voice-interview/session` | 409 `in_person` | The same |
| `POST /candidate/steps/{step_id}/attempts` | 409 `held_in_person` | The same, instead of Start |

- Add `in_person` to `getInvitationTitle` and `FINAL_REASONS` in `refusals.ts`. Handle `held_in_person` in the candidate portal.
- The candidate endpoints do not return the address. It is in the email. The personal page can say: "Your interview is at the company. The address is in your email."
- The monitoring notice of the step has its own text for in person. Show what the API returns.

## 11. Messages

### `GET /messages` (`list_messages`, `candidates.read`)

| Query | Type | Default |
|---|---|---|
| `status` | `queued`, `sent`, `failed`, `simulated` | all |
| `application_id` | UUID | all |
| `campaign_id` | UUID | all |
| `page` | from 1 | 1 |
| `page_size` | 1 to 100 | 20 |

Newest first. An empty result has `items: []` and `total: 0`. There is no filter for "without a campaign". Example: `/messages?application_id=…&status=failed&page=1&page_size=20`.

```json
{
  "status_code": 200,
  "message": "Messages fetched successfully.",
  "data": {
    "items": [
      {
        "id": "f3b1c2d4-1111-4222-8333-444455556666",
        "application_id": "a1b2c3d4-1111-4222-8333-444455556666",
        "campaign_id": null,
        "candidate_name": "Sana Example",
        "template": "voice_interview_in_person",
        "to_email": "sana@example.com",
        "subject": "Your interview for Backend Developer at our office",
        "body": "Hello Sana, …",
        "status": "sent",
        "created_at": "2026-12-26T09:00:00Z",
        "sent_at": "2026-12-26T09:00:04Z"
      }
    ],
    "total": 1,
    "page": 1,
    "page_size": 20
  }
}
```

**Breaking: `campaign_id` can be null**, for a person without a campaign.

| `template`, new | Suggested label |
|---|---|
| `added_direct` | Added by your team |
| `voice_interview_virtual` | Online interview |
| `voice_interview_in_person` | Interview at our office |

`work_task_open` and `discussion_next` are not new, but they are missing in the frontend type too.

`[personal link]`, `[interview link]` and `[interview code]` in `body` stand for the real values, which are never shown here.

`simulated` means that email is not set up on the server, so nothing was sent.

### `POST /messages/{message_id}/resend` (`resend_message`, `candidates.update`)

No body. Answer 202: `{"job_id": "…", "status": "queued"}`. Then read the list again. 409: already sent, being sent, or the person's data was deleted. A message of a withdrawn invitation fails again: create a new invitation instead.

### `POST /applications/{id}/message-preview` (`preview_message`, `candidates.update` or `reports.decide`)

Body: `{"template": "new_time", "starts_at": "…", "ends_at": "…", "time_zone": "Asia/Kolkata"}`, only `template` is required. Answer: `{"subject": "…", "body": "…"}`.

- While an in-person invitation is active, `interview_invite` and `new_time` return the text with time and place.
- Now also works for people without a campaign, for templates without a personal link. For the others: 409, "This person was added without a campaign…".

## 12. Adding a candidate

`POST /candidates` can email the person and schedule the interview in the same step. See [direct candidates, change 02](2026-12-26-direct-candidates-change-02.md).

## 13. Edge cases

| Case | What happens | Frontend |
|---|---|---|
| **Invitation** | | |
| A virtual invitation is replaced by an in-person one | Link and code stop at once | Confirm, and offer to email |
| Two team members create an invitation | The last one counts | Read the card again after saving |
| Email address is wrong | The message gets `failed` | Show the message status on the card |
| Invitation withdrawn before the email went out | The message gets `failed` | Nothing more |
| **Setup** | | |
| Two computers choose the same interviewer | The second gets `role_taken` | Load the list again |
| Two tabs in one browser | One browser is one computer: the second claim replaces the cookie, and the first role stays taken but offline | Tell the team to disconnect the unused one. Use one browser window per computer |
| A browser lost its cookie | The role stays taken | The team disconnects it, then it types the code again |
| The computer sleeps, or the tab is in the background | Browsers slow down timers, so it may count as offline | Wake lock, full screen, and a heartbeat right on `visibilitychange` and `online` |
| The microphone computer goes offline in setup | `waiting_for` has `microphone` | Choose another one |
| The interview round changes during setup | Names and roles change; a removed role gives `unknown_role` | Always draw from `stations` |
| Microphone blocked in the browser | No sound check from there | Explain how to allow it. Another computer can be the microphone |
| **Interview** | | |
| One computer breaks | `paused`, clock stops | Reconnect, or cover it |
| The microphone breaks | Moves by itself after 10 seconds | Show the new one from the heartbeat |
| All computers lose the internet | `paused`; after 10 minutes it stops | The team lets them continue |
| Same computer opens the room in two tabs | The second replaces the first | On `DUPLICATE_IDENTITY`, show "Open in another tab" and do not rejoin |
| Room disconnected for another reason | | New token, join, `candidate.ready`. Wait 1, 2, 5, then 10 seconds between tries |
| The agent disappears for a moment | A new one comes, usually within a minute | "The interviewers are coming back" |
| Removed by the team | LiveKit `PARTICIPANT_REMOVED`, then 401 | Code field, no rejoin |
| The time runs out during the interview | A started interview may finish | Follow `state`, not the clock |
| Computer clock is wrong | | Use `server_now` |
| Candidate mutes and forgets | They get a reminder, no new microphone | Show a clear "Muted" |

## 14. Frontend files to change

| File | Change |
|---|---|
| `src/lib/api/client.ts` | `interview-station` in `NOT_TEAM` (section 2) |
| `src/lib/api/urls.ts` | New groups for invitation, stations and the computer page |
| `src/features/campaigns/types.ts` | `Message.campaign_id: string \| null`; new `MessageTemplate` values |
| `src/features/campaigns/display.ts` | Labels for the new templates |
| `src/features/campaigns/components/messageList.tsx` | With `campaign_id: null`, link to `/candidates/{application_id}` instead of `/campaigns/null/…` |
| `src/features/interview/refusals.ts` | `in_person` |
| `src/features/interview/room/useCaptions.ts` | Words from `station-…` are the candidate's |
| `src/features/candidatePortal` | `held_in_person` |
| `src/features/candidates` | Invitation form and card, real control page, new fields when adding |
| `src/lib/rbac/routes.ts` | Rule for the control page: `candidates.update`. `/station` stays public |

```ts
STATIONS: {
  ALL: (id: string) => `/applications/${encodeURIComponent(id)}/interview-stations`,
  MICROPHONE: (id: string) => `/applications/${encodeURIComponent(id)}/interview-stations/microphone`,
  START: (id: string) => `/applications/${encodeURIComponent(id)}/interview-stations/start`,
  DISCONNECT: (id: string, role: string) =>
    `/applications/${encodeURIComponent(id)}/interview-stations/${role}/disconnect`,
  COVER: (id: string, role: string) => `/applications/${encodeURIComponent(id)}/interview-stations/${role}/cover`,
},
STATION: {
  OPEN: '/public/interview-stations/open',
  CLAIM: '/public/interview-stations/claim',
  HEARTBEAT: '/interview-station/heartbeat',
  SOUND_CHECK: '/interview-station/sound-check',
  CONSENT: '/interview-station/consent',
  TOKEN: '/interview-station/token',
},
```

**Designs to drop:** the candidate types a code for an in-person interview, waiting for computers on the candidate's device, and the candidate's device in the interview.

## 15. Compatibility and rollout

- **Breaking:** only `campaign_id` in `GET /messages`, which can be null. Release that frontend fix before or together with the backend.
- Virtual interviews work as before when the new fields are left out.
- **Migration:** `b7e4a2c9d615`. **New settings:** none.
- **Order:** migration, voice agent, then API and worker, then the new screens. An older voice agent refuses every new plan, also virtual ones.
- Emails need `EMAIL_API_KEY` and `EMAIL_SENDER_ADDRESS`. Without them, messages are `simulated`.

## 16. Checklist

- [ ] A virtual invitation, its link and its call still work
- [ ] In person, no screen or email of the candidate shows a code
- [ ] Every 409 `reason` of sections 4, 6 and 7 leads to a clear text
- [ ] Heartbeat runs during the interview, and on the finished screen
- [ ] Only the right computer plays each interviewer, also with a cover
- [ ] The microphone moves without a click
- [ ] A 401 on a computer shows the code field and does not touch the team's login
- [ ] Reload works on a computer in setup and in the interview
- [ ] Messages of people without a campaign open the right page
- [ ] Keyboard, screen reader and 200% zoom work on the control page and the computer page
