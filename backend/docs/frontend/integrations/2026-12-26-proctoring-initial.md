# Camera checks (proctoring) and live view

- **Date:** 2026-12-26
- **Status:** implemented on `BE/feat/session-proctoring`; not committed, merged or deployed
- **Checked:** the API flow and the worker ran once locally with LiveKit and the storage replaced by stand-ins. Not yet tried in a real LiveKit call. The examples below are written from the schemas, not copied from a server
- **Base path:** `/api/v1`. Team endpoints use the login cookie and the active organisation, candidate endpoints the interview cookie
- **OpenAPI tags:** `proctoring`, `live view`, and the voice interview tags for the changed endpoints
- **Related:** [voice interviews](2026-12-25-voice-interview-initial.md), [rules and limits](../../backend/logic/proctoring.md)

HR ticks "Enable proctoring" for an interview. If the candidate agrees, a hidden server program looks at their camera and notes things such as a second person or a phone, with a picture. A person reviews the notes. They never change a mark or a stage, so never write "cheating detected".

**The page does not detect anything itself.** It turns the camera on, asks for agreement, shows the scan and the warnings, and shows HR the result.

## How it works

```text
HR         ticks "Enable proctoring" and invites ........... step 1
Candidate  opens the link, answers yes or no ............... step 2
             no  -> normal interview, HR sees "not_agreed"
             yes -> needs_camera is true
Candidate  tests the computer, joins with the camera on .... step 3
             scan is null -> the interviewer is on the way
             scan is set  -> room scan first ............... step 4
Live       server looks at the camera
             -> warnings reach the page ................... step 5
             page sends its own events .................... step 6
HR         can watch live .................................. step 8
HR         opens the report, confirms or dismisses ......... step 7
```

## What to build

| Step | Who | Without it |
|---|---|---|
| 1. Checkbox | HR | Nothing is ever proctored |
| 2. Yes or no in the consent | Candidate | Every answer counts as **no** |
| 3. Camera on | Candidate | HR gets "camera off" notes for everyone |
| 4. Scan screen | Candidate | People with a required scan wait and do not know why, and the interviewer can come late |
| 5. Warnings | Candidate | Works, but nobody is told that the room is too dark |
| 6. Page events | Candidate | Works, without paste and mute notes |
| 7. Integrity report | HR | Notes are saved, but nobody sees them |
| 8. Live view | HR | Works. Independent of proctoring |

**Release steps 1 to 4 together.** Build 7 next. Interviews without the tick need no change, apart from the new consent version, which the page shows as it comes.

## Three things in the current page that break this

All paths are in `frontend/src/features/interview/`.

1. **Messages of the proctor are dropped.** `useInterviewEvents.ts` accepts only `from?.isAgent`, and ignores a `seq` that is not above the last one. Messages of the proctor have **no participant** and always `seq: 0`. Handle `proctor.*` before both checks. See step 5.
2. **"Try again" during a scan.** `roomSection.tsx` offers it after 25 seconds without an interviewer (`LONG_WAIT_MS`), and it calls `/session` again. During a scan, waiting is normal: hide that notice until `is_interviewer_sent` is true, and start the 25 seconds then.
3. **The camera depends on the recording.** Three places look at `recording_mode === 'video'`. See step 3.

## 1. The checkbox

There is no screen yet that sends a voice invitation. `candidates/components/interviewComingSoon.tsx` holds its place, so the box belongs to that screen when it is built.

| Endpoint | Change |
|---|---|
| `GET /proctoring/options` | New. Requires `candidates.update` or `campaigns.update` |
| `POST /applications/{id}/voice-invitation` | Optional `proctoring`. Left out: as the interview round says; without a campaign that is off |
| `GET /applications/{id}/voice-invitation` | `invitation.proctoring`. Null means off, for older invitations |
| `PUT /rounds/{step_id}/interview-setup` | Optional `proctoring`. `is_enabled` is only how the box starts. Left out: the saved value stays |
| `GET /campaigns/{id}/rounds`, `GET /campaigns/{id}`, templates | `interview_setup.proctoring` of an interview round. Null means off |

`GET /proctoring/options`:

```json
{
  "status_code": 200,
  "message": "Proctoring options fetched successfully.",
  "data": {
    "can_proctor": true,
    "standard": {
      "detectors": {
        "multiple_people": true, "phones": true, "laptops": true, "no_face": true,
        "face_not_visible": true, "head_turn": true, "gaze": true, "low_light": true
      },
      "is_camera_required": true,
      "sensitivity": "medium",
      "is_scan_required": false,
      "scan_seconds": 20,
      "show_warnings": true,
      "snapshot_seconds": 60,
      "retention_days": 90
    }
  }
}
```

With `can_proctor` false, disable the box and say that this server is not set up for it.

What to add to the invitation:

```json
{ "proctoring": { "is_enabled": true } }
```

- **In a campaign, send only `is_enabled`.** The details belong to the round, the same for everyone. Sending `settings` gives 409 with `data.reason` `own_proctoring`.
- **Without a campaign**, `settings` can be sent too. Left out: the standard settings.
- Changing the box of a round removes the approval of that round while the campaign is a draft. After that, the approval stays. Warn about it, and let them approve again.
- A sent invitation never changes. To change the box, send a new invitation. The old link then stops working, so say so.

| Setting | Values | Label |
|---|---|---|
| `detectors.*` | on or off | One switch each. Page events have no switch: they are always saved |
| `is_camera_required` | on or off | Notes when the camera is off. It never stops an interview |
| `sensitivity` | `low`, `medium`, `high` | How soon something is noted |
| `is_scan_required` | on or off | Show the room before the interview |
| `scan_seconds` | 10 to 60 | |
| `show_warnings` | on or off | Tell the candidate about things they can fix |
| `snapshot_seconds` | 0 to 600, 0 is off | A picture every so many seconds |
| `retention_days` | 1 to 365 | Pictures are deleted after this, or sooner if the organisation keeps data for less time |

Suggest switching `laptops` off for people with a separate webcam, because their own laptop can be in the picture.

## 2. Consent

`CONSENT_VERSION` is now 3, so everyone agrees again, also someone who rejoins a running call. Take the version from `consent.version`, as today.

`GET /candidate/voice-interview` has two new fields:

| Field | Meaning |
|---|---|
| `consent.proctoring_notice` | Same shape as the other notices. **Not null: show it with its own yes and no.** Null: do not ask |
| `needs_camera` | Turn the camera on. Only right after the consent was saved |

`POST /candidate/voice-interview/consent`:

```json
{
  "version": 3,
  "accepted": true,
  "monitoring_version": null,
  "accept_proctoring": true
}
```

- Show two choices, neither chosen at first, and ask for one before "Agree and continue". Do not make yes the default.
- A no never stops the interview, and is asked only once. Do not ask "are you sure?".
- Do not put this notice in the `notices` list of `consentStep.tsx`: that list has one shared checkbox.
- **`accept_proctoring` left out counts as no.** Send null only when there was no `proctoring_notice`.
- 409 `consent_changed`: load the notices again, as today. Clear the yes or no too.

## 3. The camera

Replace `recording_mode === 'video'` with `needs_camera` in these three places:

| File | Line of code |
|---|---|
| `components/interviewSection.tsx` | `needsCamera={...}` of `ComputerStep` |
| `components/interviewSection.tsx` | `media.open({ camera: ... })` in `onEnter` |
| `components/roomSection.tsx` | `const hasCamera = ...` |

- `useAcceptConsent` already loads the interview again after saving, so `needs_camera` is up to date for the computer test.
- **Keep `recording_mode` for texts about recording.** Camera checks are not a video recording: only single pictures are saved.
- If the browser refuses the camera, let them go on, as `ComputerStep` does now. HR sees that the camera was off.
- `ComputerStep` then says "Without a camera, the recording does not show you." That is wrong when only sound is recorded. Use "Without a camera, the hiring team sees a note that it was off."
- 640x360, as `mediaStore.ts` has it now, is enough.

## 4. Room scan

`POST /candidate/voice-interview/session` has a new field `scan`:

```json
{
  "session_id": "…", "url": "wss://…", "token": "…", "is_new": true,
  "scan": { "seconds": 20, "check_every_seconds": 5 }
}
```

Null: the interviewer is on the way, nothing changes. When it is set, the interviewer waits:

1. Join the room with the camera on.
2. Ask them to turn the camera slowly around the room.
3. Call `POST /candidate/voice-interview/scan/check` (no body) every `check_every_seconds` until `is_interviewer_sent` is true. **Do not call `/session` for this.** Joining again after a lost connection is fine.
4. Play a **sound** at the end. People who turn a laptop cannot see the screen. `media.playTestSound()` can do it.
5. Show the result, then wait for the interviewer as usual.

| `scan/check` answers | Show |
|---|---|
| `{"is_interviewer_sent": false, "is_scanning": false, "result": null}` | "Getting ready…" |
| `{"is_interviewer_sent": false, "is_scanning": true, "result": null}` | Countdown of `seconds` |
| `{"is_interviewer_sent": true, "is_scanning": false, "result": {"status": "passed", "issues": []}}` | "Thank you. Your interviewer is joining." |
| … `"result": {"status": "issues_found", "issues": ["scan_device_detected"]}` | The same, with a neutral line: "We noticed a phone or laptop. The hiring team will see a note." |
| … `"result": {"status": "skipped", "issues": []}` | "Your interviewer is joining." Nothing went wrong for them |

- `issues` holds `scan_multiple_people` and `scan_device_detected`. They never stop the interview.
- **This call also sends the interviewer when the scan takes too long**, so keep calling it. The wait lasts at most about `seconds` + 50.
- The countdown is a guide: `is_scanning` can be a few seconds late. At 0, show "Almost done…" until the answer comes.
- Camera off during the scan: it starts again. Ask them to turn it on, and start the countdown again.
- After a reload, `/session` gives `scan` again if it is still needed.
- 404: no interview is going on. Load `GET /candidate/voice-interview` again. Other failures: try again at the next turn.

## 5. Messages in the room

On the topic `verviq.events`:

```json
{
  "v": 1, "id": "…", "interview_id": "…", "type": "proctor.warning",
  "sender": "proctor", "at": "2026-12-26T10:15:00+00:00", "seq": 0,
  "payload": { "code": "environment_too_dark", "text": "It is too dark to see you. Please turn on a light." }
}
```

| `type` | `payload` | Show |
|---|---|---|
| `proctor.warning` | `{code, text}` | `text`, small and for a few seconds. At most one of each text a minute |
| `proctor.scan_completed` | `{status, issues}` | The result of the scan, sooner than the next check. Keep checking until `is_interviewer_sent` |

`code` is `no_face_detected`, `face_not_visible`, `environment_too_dark` or `camera_off`. Candidates are never told about gaze, phones or other people.

They come from the server, so LiveKit gives **no participant**. In `useInterviewEvents.ts`:

```ts
const onData = (payload: Uint8Array, from?: RemoteParticipant, _kind?: unknown, topic?: string) => {
  if (topic !== ROOM_TOPIC) return;
  // From the server itself. A person in the room always comes with a participant.
  if (!from) onProctorMessage(payload);
  else if (from.isAgent) onMessage(payload, from);
};
```

`onProctorMessage` needs its own schema for the two types and must not look at `seq`. To ignore a repeated message, compare `id`.

## 6. Page events

`POST /candidate/voice-interview/events` takes two new kinds in the usual format. Add them to `BrowserEventKind`, and send them with `note(...)`:

| `kind` | When |
|---|---|
| `paste` | They paste, or try to in the chat, where it is blocked. **Never send the text** |
| `microphone_muted` | They mute themselves. Not when a pause mutes them |

A repeated one within 10 seconds is ignored, so the page does not have to count.

## 7. Integrity report

`{id}` is the voice session, `id` in `GET /applications/{id}/voice-interviews`. Requires `candidates.read`, or `candidates.review` for assigned campaigns.

### Summary: `GET /voice-interviews/{id}/integrity`

```json
{
  "status": "finished",
  "is_review_suggested": true,
  "critical_count": 1,
  "unreviewed_count": 3,
  "counts": [
    { "source": "camera", "type": "environment_too_dark", "severity": "critical", "count": 1 },
    { "source": "camera", "type": "prohibited_device_detected", "severity": "warning", "count": 1 },
    { "source": "page", "type": "paste", "severity": "warning", "count": 1 }
  ],
  "scan": { "status": "passed", "issues": [] },
  "camera_off_seconds": 0,
  "reference_photo": { "url": "https://…", "taken_at": "2026-12-26T10:01:12Z" },
  "started_at": "2026-12-26T10:00:41Z",
  "ended_at": "2026-12-26T10:31:05Z"
}
```

| `status` | Text for HR |
|---|---|
| `off` | Camera checks were not turned on |
| `not_agreed` | The candidate did not agree to camera checks |
| `excused` | No camera checks, because of approved help |
| `unavailable` | Camera checks were not available |
| `waiting`, `scanning`, `live` | Going on now |
| `finished` | Show the numbers |

The first four say **nothing against the candidate**. Show them neutrally, never in red.

`is_review_suggested` true: "Someone should look at the timeline". Never call it a result or a risk score.

### Timeline: `GET /voice-interviews/{id}/integrity/timeline`

```json
{
  "items": [
    {
      "id": "…",
      "source": "camera",
      "type": "prohibited_device_detected",
      "severity": "warning",
      "mode": "live",
      "occurred_at": "2026-12-26T10:12:30Z",
      "duration_ms": 1000,
      "details": { "devices": [{ "label": "cell phone", "score": 0.71, "box": [410, 180, 470, 290] }] },
      "is_snapshot": false,
      "evidence_status": "uploaded",
      "snapshot_url": "https://…",
      "recording": { "recording_id": "…", "offset_ms": 690000 },
      "can_review": true,
      "review_status": "unreviewed",
      "review_note": null,
      "reviewed_at": null
    }
  ],
  "is_live": false,
  "server_now": "2026-12-26T11:00:00Z"
}
```

| `type` | Label | `details` |
|---|---|---|
| `multiple_people_detected` | More than one person | `people`, `faces` |
| `prohibited_device_detected` | Phone or laptop | `devices`: `label` is `cell phone` or `laptop`, `score`, `box` |
| `no_face_detected` | Nobody in the picture | |
| `face_not_visible` | Face not visible | `people` |
| `head_turned_pattern`, `head_turn_long` | Head turned away, for a long time | `direction` |
| `gaze_off_screen_pattern`, `gaze_long` | Looked away, for a long time | `direction`, `confidence` |
| `environment_too_dark` | Room too dark | `brightness`, 0 to 255 |
| `camera_off` | Camera off | |
| `scan_multiple_people`, `scan_device_detected` | Room scan: another person, a device | as above |
| `reference_photo`, `periodic_snapshot`, `scan_snapshot`, `scan_completed` | Only for context, `is_snapshot` true | |
| `page_hidden`, `window_blurred`, `fullscreen_left`, `paste`, `microphone_muted` | `source` is `page` | `text` |

- Show `is_snapshot` items apart, such as in a row of pictures, not as something noticed.
- Show an unknown `type` with a plain label instead of failing: more can come.
- `box` is left, top, right, bottom in pixels of the camera picture. The saved picture is at most 640 wide, so scale the box if the camera is larger.
- `direction` is left or right as seen in the picture.
- `duration_ms` is how long it had lasted **when it was noted**, not in total.
- Two items with the same direction can belong to one moment: a warning after 5 seconds and a critical one after 20.
- Gaze is weak evidence. Say so, and show `confidence` as a percentage.
- `snapshot_url` works for **5 minutes**. When a picture fails to load, load the timeline again. Do not store the link.
- `evidence_status`: `none`, `pending` (coming, show a placeholder), `uploaded`, `lost` (could not be saved), `deleted` (kept long enough).
- "Play this moment": get a link with `POST /applications/{application_id}/recordings/{recording_id}/link`, and start at `offset_ms`. No button when `recording` is null.
- No items: "Nothing was noticed". Only write this when `status` is `finished`.

### Review: `PUT /voice-interviews/{id}/integrity/{event_id}/review`

```json
{ "status": "confirmed", "note": "A phone is on the desk." }
```

`status` is `confirmed` or `dismissed`, `note` is optional and up to 2000 characters. Offer it when `can_review` is true. The answer is the changed item: put it in the list, and load the summary again. A review can be changed, but not taken back to `unreviewed`.

## 8. Live view

Works for every live interview, also without camera checks. Requires the same rights as the report.

| Endpoint | Purpose |
|---|---|
| `GET /voice-interviews/live` | Interviews that are live and that this person may open |
| `POST /voice-interviews/{id}/live-view` | Start watching |
| `POST /voice-interviews/{id}/live-view/{viewing_id}/confirm` | Every 15 seconds. On 409, leave the room |
| `POST /voice-interviews/{id}/live-view/{viewing_id}/end` | Leave. Safe to repeat |
| `GET /voice-interviews/{id}/viewings` | Who watched. Requires `settings.update` |

An item of `/live`: `session_id`, `application_id`, `candidate_name`, `job_title`, `started_at`, `is_in_discussion`, `is_proctored`, `watched_by` (names).

Starting returns:

```json
{
  "viewing_id": "…", "url": "wss://…", "token": "…", "confirm_every_seconds": 15,
  "has_camera": true, "is_in_discussion": false,
  "started_at": "2026-12-26T10:00:41Z", "ends_at": "2026-12-26T10:30:41Z"
}
```

1. Join with the token within 2 minutes. **Never ask for a microphone or camera**: the token cannot publish.
2. Start with the sound **muted**, with a button for it.
3. Show the candidate's video, who speaks, captions (`lk.transcription`), the timer (`interview.timer_sync`, every 10 seconds) and a button to leave. With `has_camera` false, say that this interview has only sound.
4. Call `confirm` every `confirm_every_seconds`. After 45 seconds without it, the server takes the viewer out.
5. For camera events, load the timeline once, then every 5 seconds with `?changed_after=` set to the last `server_now`. Replace items with the same `id`: some come again on purpose. Stop when `is_live` is false.
6. On leaving, call `end`. A closed tab ends by itself after 45 seconds.

Do not send `candidate.*` messages: the token does not allow it. Tell viewers that every viewing is recorded.

| 409 `data.reason` | When | Show |
|---|---|---|
| `not_live` | Start | This interview is not live |
| `viewer_limit` | Start | `message`: it names who watches |
| `not_agreed` | Start | The candidate agreed to an older notice, without live viewing |
| `turned_off` | Start | Live viewing is turned off |
| `interview_ended` | Confirm | The interview has ended. Link to the report |
| `no_permission` | Confirm | You can no longer watch this interview |
| `timed_out` | Confirm | The connection was lost. Offer to watch again |
| `replaced` | Confirm | You opened it in another tab |
| `left` | Confirm | Close the view |

503 at the start: the voice service is not available. Offer to try again.

## Errors everywhere

The usual envelope: `{status_code, message, data}`. `message` can be shown.

| Status | Team | Candidate |
|---|---|---|
| 401 | Not logged in | The interview cookie ended: show the code form |
| 403 | No permission: hide the feature | Wrong origin |
| 404 | Unknown, another organisation, or not assigned | No interview is going on |
| 409 | See `data.reason` | See `data.reason` |
| 422 | Validation, per field | Validation, per field |

## Checklist

- [ ] Box off: the interview is exactly as before, apart from the consent version
- [ ] Yes: the camera is on, also when only sound is recorded
- [ ] No: the interview starts, and the report says "did not agree" neutrally
- [ ] Browser refuses the camera: the interview goes on
- [ ] Scan: countdown, sound, result, no "Try again" notice, no repeated `/session`
- [ ] Dark room: the warning appears for a few seconds
- [ ] Report: pictures load again after 5 minutes, and reviewing works
- [ ] Live view: no question for a microphone, starts muted, a second person sees who watches

## Rollout

- **Breaking changes:** none in the fields. Everyone has to agree again, so deploy when no interview is live.
- **Order:** the backend can go first. With the old page, no invitation asks for proctoring.
- **Backend needs:** migration `d4b9e2c7f613`, `REDIS_URL`, and the proctor worker running. Without `REDIS_URL`, `can_proctor` is false and everything else works.
- **Frontend settings:** none new.
- **Known limits:** not yet tried in a real LiveKit call. Captions and messages for a hidden viewer should be checked there first.
