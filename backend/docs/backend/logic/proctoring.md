# Camera checks and live view

A separate program, `proctor_worker/`, looks at the candidate's camera during a voice interview. Everything it notices is an event for a person to review. It never changes a mark or a stage, recognises nobody, and does not listen.

## When it runs

`proctoring/utils.find_setup` decides, and every step asks it. All of these must be true:

- The box was ticked when the invitation was sent. The copy on the invitation never changes.
- The candidate said yes to camera checks.
- They have no approved help without a camera (`camera_off`). It also ends running checks.
- The interview is a hiring interview, or `PROCTORING_HIRING_ONLY=false`.
- `REDIS_URL` is set.

Otherwise the interview goes on as usual, and `proctoring_session.status` keeps the reason: `not_agreed`, `excused` or `unavailable`.

## The way of an event

```
join → row in proctoring_session, room in the Redis hash proctor:rooms
  → a worker takes the lock, joins unseen, looks at 3 pictures a second
  → rules → event and picture in Redis (1 hour)
  → every 5 seconds: internal API → proctoring_event + job upload_evidence
  → scripts.worker: Redis → private storage
```

- **One proctor for each room.** The lock lasts 30 seconds and is renewed every 10. After a crash another worker takes over, with the state of the rules, so nothing is noted twice.
- **It leaves by itself**, because an unseen person keeps a LiveKit room open: when the interview ends, or when the candidate was away for 200 seconds.
- **Pauses:** nothing counts while the interviewer has paused the interview.

## Rules

A condition has to last. Then it is noted once, and again only after it ended and `PROCTOR_COOLDOWN_S` passed.

| Event | Condition | Low / medium / high | Severity |
|---|---|---|---|
| `multiple_people_detected` | More than one person or face | 2 / 1 / 1 s | warning |
| `prohibited_device_detected` | Phone or laptop | 2 / 1 / 1 s | warning |
| `no_face_detected` | Nobody and no device, and not dark | 2 / 1 / 1 s | warning |
| `face_not_visible` | A person without a face, and not dark | 5 / 3 / 2 s | warning |
| `head_turned_pattern`, `head_turn_long` | Head turned left or right | 8 / 5 / 4 s, 30 / 20 / 15 s | warning, critical |
| `gaze_off_screen_pattern`, `gaze_long` | Eyes left, right or up, with the head straight | the same | warning, critical |
| `gaze_off_screen_pattern` | Eyes down. Never critical, because people who type look down | 8 / 5 / 4 s | warning |
| `environment_too_dark` | Mean brightness below 35 / 45 / 55 | 5 / 3 / 2 s | critical |
| `camera_off` | The candidate is there, the camera is off and required. The first 30 seconds do not count | 10 / 5 / 5 s | critical |

All numbers are in `proctor_worker/thresholds.py`. To tune them, run `python -m proctor_worker.replay clip.mp4`.

**Gaze is weak evidence.** The worker learns each person's normal eye position from 12 samples (confidence 0.65, then 0.85). Gaze alone never sets `is_review_suggested`.

## Messages to the candidate

With `show_warnings`, the worker sends `proctor.warning` for things they can fix: nobody or no face in the picture, a dark room, the camera off, a phone or another computer, and another person. The same text comes at most once a minute. The words say "it looks like", because the search can be wrong. Gaze and a turned head are never mentioned. A message never stops the interview, and the note is saved with or without it.

## In the candidate report

`GET /applications/{id}/report` has `camera_checks`: status and counts for each interview whose box was ticked. They are not part of `checks`, `checks_to_review` or the score. The pictures and the review are in the integrity timeline of the interview.

## Scan

With `is_scan_required`, joining opens the room without the interviewer. The interviewer is sent when the scan has a result, when no proctor came within 15 seconds, or 30 seconds after the scan should have ended. The page's check every 5 seconds does this; the job worker does it each minute for closed pages. Whoever saves `agent_sent_at` sends, so only one comes. Problems never stop the interview.

## Pictures

WEBP, at most 640 pixels wide, private, with links for 5 minutes. They are deleted after `retention_days`, or earlier when the organisation keeps data for a shorter time. Deleting a candidate's data deletes them at the next sweep. When a picture could not be uploaded, the event stays and says `lost`.

## Live view

- The token can only watch one room. It limits joining, not staying, so the page confirms every 15 seconds and the rights are checked each time. After 45 seconds of silence the next sweep (each minute) removes the viewer.
- Start and end are in the audit log. Admins of the organisation see the list with `settings.update`.
- Refused for candidates who agreed to a notice older than version 3.

## Limits

- **LiveKit minutes:** a proctor and a viewer are participants, so each probably adds the length of the interview to the participant minutes. Not measured yet. The worker logs `connected seconds` for each interview.
- **Processor:** on an Apple silicon Mac about 220 ms for one search for people and devices with 2 threads, and 10 ms for the face. That is about 0.65 of a core for each interview. Measure it on the real host, then set `PROCTOR_MAX_SESSIONS_PER_WORKER`.
- **Not tuned yet** on pictures from real interviews.
