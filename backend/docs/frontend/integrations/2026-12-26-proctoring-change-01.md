# Camera checks: change 01, warnings for phones and other people, and camera checks in the candidate report

- **Date:** 2026-12-26
- **Status:** implemented in the working tree; not committed or deployed
- **Verification:** static checks, the generated OpenAPI schema, and one read-only run of the new report query on saved data. The new warnings have not been tried in a real call
- **Changes:** [initial note](2026-12-26-proctoring-initial.md), which stays the full reference, and [the candidate report](2026-12-26-campaign-flow-change-13.md)
- **Base path:** `/api/v1`

## Before and after

| Part | Before | Now |
|---|---|---|
| `payload.code` of `proctor.warning` | 4 codes. Candidates were never told about phones or other people | Also `prohibited_device_detected` and `multiple_people_detected` |
| `GET /applications/{id}/report` | Said nothing about the camera checks | New field `camera_checks` |

No field, endpoint, permission or error was removed. Candidates are still not told about gaze or a turned head, because those are weak evidence.

## What the frontend has to do

Tasks 1 to 4 are built in the working tree of `frontend/`, not committed. Only lint and the type check ran; it was not opened in a browser. The sections below say what was agreed.

| # | Who sees it | Task | State |
|---|---|---|---|
| 1 | Candidate | Show the warnings | Built: `useInterviewEvents.ts`, `roomEvents.ts` |
| 2 | HR | Show `camera_checks` in the candidate report | Built: `reports/components/cameraCheckList.tsx` |
| 3 | HR | Build the integrity view: pictures, times, review | Built: `voiceInterviews/components/cameraChecksView.tsx` |
| 4 | Candidate | Send `paste` | Built: `chatPanel.tsx`, `roomSection.tsx` |
| 5 | HR | Live view | Not built. Optional, step 8 of the initial note |

The checkbox, the consent, the camera and the room scan (steps 1 to 4 of the initial note) are already built. The page does not detect anything itself and uploads no pictures: the server does both.

## 1. Show the warnings

Messages come through the LiveKit room, topic `verviq.events`:

```json
{
  "v": 1, "id": "…", "interview_id": "…", "type": "proctor.warning",
  "sender": "proctor", "at": "2026-12-26T10:15:00+00:00", "seq": 0,
  "payload": {
    "code": "prohibited_device_detected",
    "text": "It looks like there is a phone or another computer in the picture. If you are not using it for this interview, please put it away."
  }
}
```

| `code` | `text` |
|---|---|
| `prohibited_device_detected` | It looks like there is a phone or another computer in the picture. If you are not using it for this interview, please put it away. |
| `multiple_people_detected` | It looks like someone else is in the picture. Please be alone in the room. |
| `no_face_detected`, `face_not_visible` | Please keep your face in view. |
| `environment_too_dark` | It is too dark to see you. Please turn on a light. |
| `camera_off` | Your camera is off. Please turn it on. |

They were dropped because `useInterviewEvents.ts` accepted only `from?.isAgent`. A message from the server has **no participant**, and its `seq` is always 0.

`src/features/interview/roomEvents.ts`:

```ts
const proctorWarning = envelope('proctor.warning', z.object({ code: z.string(), text: z.string() })).extend({
  sender: z.literal('proctor'),
});

export function readProctorWarning(data: Uint8Array) {
  try {
    return proctorWarning.safeParse(JSON.parse(new TextDecoder().decode(data))).data;
  } catch {
    return undefined;
  }
}
```

`src/features/interview/useInterviewEvents.ts`:

```ts
const lastWarningId = useRef('');

const onProctorMessage = useEffectEvent((payload: Uint8Array) => {
  const warning = readProctorWarning(payload);
  if (!warning || warning.id === lastWarningId.current) return;
  lastWarningId.current = warning.id;
  // With the text as the id, a repeated warning replaces the one on the screen
  notify.warning(warning.payload.text, warning.payload.text);
});

// In the effect that already listens to RoomEvent.DataReceived
const onData = (payload: Uint8Array, from?: RemoteParticipant, _kind?: unknown, topic?: string) => {
  if (topic !== ROOM_TOPIC) return;
  if (!from) onProctorMessage(payload);
  else if (from.isAgent) onMessage(payload, from);
};
```

- Show `text` as it comes, so an unknown `code` works too.
- Never pause, block or end the interview because of a warning. The detection can be wrong.
- The same text comes at most once a minute, so the page does not have to count.
- There is no message when the problem is solved. Let the notice close by itself.
- HR can switch these messages off with `show_warnings`. The notes are saved either way.
- `proctor.scan_completed` also comes on this topic. It can be ignored, because `scan/check` already gives the result.

## 2. Camera checks in the candidate report

`GET /applications/{id}/report`, same permission as before:

```json
{
  "camera_checks": [
    {
      "session_id": "…",
      "status": "finished",
      "is_review_suggested": true,
      "critical_count": 0,
      "unreviewed_count": 11,
      "counts": [
        { "source": "camera", "type": "multiple_people_detected", "severity": "warning", "count": 2 },
        { "source": "camera", "type": "prohibited_device_detected", "severity": "warning", "count": 8 },
        { "source": "camera", "type": "face_not_visible", "severity": "warning", "count": 1 }
      ],
      "started_at": "2026-12-26T10:00:41Z",
      "ended_at": "2026-12-26T10:31:05Z"
    }
  ]
}
```

`src/features/reports/types.ts`:

```ts
export type ReportCameraChecks = {
  session_id: string;
  status: 'waiting' | 'scanning' | 'live' | 'finished' | 'not_agreed' | 'excused' | 'unavailable';
  is_review_suggested: boolean;
  critical_count: number;
  unreviewed_count: number;
  counts: { source: 'camera' | 'page'; type: string; severity: 'info' | 'warning' | 'critical'; count: number }[];
  started_at: string | null;
  ended_at: string | null;
};

// In Report. Optional until the backend is deployed
camera_checks?: ReportCameraChecks[];
```

- One item for each voice interview whose box was ticked, the oldest first. An empty list: camera checks were not turned on, so show nothing.
- These notes are **not** in `checks` or `checks_to_review`. Do not send them to `/warnings/{id}/review`.
- Show the label and the count of each type, and a button "See pictures and review" that opens the view of task 3 with `session_id`.
- Write "Nothing was noticed" only when `status` is `finished` and `counts` is empty.
- `not_agreed`, `excused` and `unavailable` say nothing against the candidate. Use the texts of the initial note, step 7, never in red.

## 3. The integrity view

Good place: a fourth view "Camera checks" in `voiceInterviews/components/interviewResults.tsx`, next to "Notes about the call". `session_id` is `VoiceInterview.id`.

Add to `urls.VOICE_INTERVIEWS`:

```ts
INTEGRITY: (id: string) => `/voice-interviews/${encodeURIComponent(id)}/integrity`,
INTEGRITY_TIMELINE: (id: string) => `/voice-interviews/${encodeURIComponent(id)}/integrity/timeline`,
REVIEW_INTEGRITY: (id: string, eventId: string) =>
  `/voice-interviews/${encodeURIComponent(id)}/integrity/${encodeURIComponent(eventId)}/review`,
```

| Request | Use |
|---|---|
| `GET …/integrity` | Status, counts, scan result, reference photo |
| `GET …/integrity/timeline` | Every note with time, details, picture and place in the recording |
| `PUT …/integrity/{event_id}/review` | `{"status": "confirmed" \| "dismissed", "note": ""}`. The answer is the changed item |

Requires `candidates.read`, or `candidates.review` for assigned campaigns. Fields, labels and examples are in step 7 of the initial note. The most important rules:

- `snapshot_url` works for **5 minutes**. Load the timeline again when a picture fails. Never store the link.
- Opening the timeline is written to the audit log, so load it only when someone opens this view, and do not load it again on window focus.
- Show items with `is_snapshot` in a separate row of pictures, not as something noticed.
- The timeline also holds page events. The view leaves them out, because "Notes about the call" already shows them.
- After a review, load the summary and the candidate report again.

| State | Show |
|---|---|
| Loading | "Loading the camera checks…" |
| 403 | Hide the view |
| 404 | Not found, or not assigned to this person |
| `evidence_status` `pending` | Placeholder: the picture is coming |
| `evidence_status` `lost` or `deleted` | "The picture could not be saved" or "The picture was deleted after the agreed time" |

## 4. Page events

Add `'paste'` to `BrowserEventKind` in `interview/types.ts`, and call `note('paste')` where `chatPanel.tsx` refuses a paste. Never send the text.

`microphone_muted` of the initial note is optional: the voice agent already notes when the microphone is muted.

## Checklist

- [ ] Hold a phone in view for 2 seconds: the notice appears, and the interview goes on
- [ ] A second person in view: the notice appears
- [ ] `show_warnings` off: no notice, but the note is in the timeline
- [ ] Report of a candidate with camera checks: counts and the button show
- [ ] Report of a candidate without them: no empty section
- [ ] Pictures load, also again after 5 minutes. Confirm and dismiss work

## Rollout

- **Breaking changes, migration and settings:** none. An older page ignores both changes.
- **Deploy** the API and the proctor worker. The warnings come from the worker.
- **The worker has to run.** Without it the interview works, but the status is `unavailable` and nothing is saved.
