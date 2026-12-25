# Score of the group discussion, recordings and transcript export: initial

- **Date:** 2026-12-26
- **Status:** backend implemented on `BE/feat/gd-session`; not merged or deployed. **Nothing of it is built in the frontend yet**
- **Breaking changes:** no field was removed or renamed. Three things change for users, see section 1
- **Before use:** `alembic upgrade head` (`b8e5d2a9f473`), then restart API, worker and agent
- **Rules behind it:** [scores of group discussions](../../backend/logic/group-discussion-scores.md) · **The discussion itself:** [group discussion](2026-12-26-group-discussion-initial.md)

After a call with a group discussion, AI scores how the candidate took part. Every score has quotes that lead to the moment in the recording. A person can change a score, leave the discussion out, or have it scored again.

Base path `/api/v1`, login cookie, organisation of the session. Answers are `{status_code, message, data}`. A record of another organisation gives 404.

## 1. What changes without any frontend work

| Change | Do |
|---|---|
| The score of an interview round can include the discussion | Show the parts, section 6. Otherwise HR sees a number that no longer matches the answers |
| The round has no score while the discussion is being scored, or when that failed | Show the next action. It says "Score the group discussion again" after a failure |
| The consent text has version 2 | Show it as it comes. Candidates who agreed but have not finished agree again |

## 2. The flow

```mermaid
sequenceDiagram
    participant C as Candidate page
    participant API
    participant W as Worker
    actor HR
    C->>API: consent (version 2), then the call
    Note over API: The recording starts when the agent joins
    API->>W: call ended: score the discussion
    HR->>API: GET …/discussion-evaluation
    API-->>HR: state processing (ask again every 5 s)
    W->>W: measure, two AI passes, check quotes
    HR->>API: GET …/discussion-evaluation
    API-->>HR: state ready, with everything
    HR->>API: POST /applications/{id}/recordings/{id}/link (on play)
    API-->>HR: link for 5 minutes
```

## 3. Endpoints

| Method and path | Permission | Purpose |
|---|---|---|
| `GET /discussion-rubric` | `group_discussions.read` or `campaigns.read` | Competencies and standard weights for the setup form |
| `GET /voice-interviews/{session_id}/discussion-evaluation` | `candidates.read`, or `candidates.review` for assigned campaigns | Everything for the report |
| `POST /voice-interviews/{session_id}/discussion-evaluation` | `candidates.update` | Score again. 202 |
| `PATCH …/discussion-evaluation/competencies/{code}` | `candidates.update` | Change one score, or take the change back |
| `PATCH …/discussion-evaluation/counting` | `candidates.update` | Count the discussion in the round, or leave it out |
| `GET /voice-interviews/{session_id}/transcript/export?format=text\|json` | `candidates.read` or `candidates.review` | Transcript as a file |

`session_id` comes from the existing `GET /applications/{id}/voice-interviews`.

Changed answers, all with new fields only:

| Endpoint | New |
|---|---|
| `GET /voice-interviews/{id}/transcript` | Each line: `round_id`, `phase`, `is_fixed_line`, `moment`. `discussion.is_scored` can be `true` |
| `GET /applications/{id}/recordings` | `skipped`: why there is no recording |
| `GET /applications/{id}` | `parts` in each step score |
| `GET`, `PATCH /organisation` | `recording_retention_days` |
| Round setup, templates, invitation | `group_discussion.round_weight`, `.competency_weights` |

## 4. The report

`GET /voice-interviews/{session_id}/discussion-evaluation`. Shortened:

```json
{
  "state": "ready",
  "marks_hidden": false,
  "can_change": true,
  "topic": "Is a four-day work week practical for most companies?",
  "duration_s": 602,
  "has_finished": true,
  "target_share_min": 25,
  "target_share_max": 35,
  "speaking": [
    {"speaker_id": "candidate", "name": "Rahul", "is_candidate": true, "is_moderator": false, "speaking_s": 148.2, "share": 27.4, "turns": 9}
  ],
  "score": {
    "version": 1,
    "status": "ready",
    "rubric_version": 1,
    "created_at": "2026-12-26T10:12:00Z",
    "overall": 3.8,
    "original_overall": 3.6,
    "band": "good",
    "confidence": "high",
    "coverage": [],
    "flags": ["ai_disagreed"],
    "needs_review": true,
    "round": {"weight": 20, "mark": 76, "is_counted": true, "was_excluded": false, "reason": ""},
    "competencies": [
      {
        "code": "listening",
        "name": "Active listening",
        "description": "…",
        "weight": 15,
        "score": 4.5,
        "original_score": 3.7,
        "ai_scores": [3, 4],
        "ai_score": 3.5,
        "metric_score": 4.0,
        "anchor": "Sometimes responds to others …",
        "confidence": "high",
        "needs_review": false,
        "evidence": [
          {
            "line_id": "7c0e…", "speaker_id": null, "name": "Rahul", "at": "04:12",
            "moment": {"recording_id": "91ab…", "offset_ms": 262400},
            "quote": "Arjun makes a fair point about graduates", "why": "Takes up a point by name"
          }
        ],
        "rationale": "Refers to two people by name and answers them.",
        "override": {"score": 4.5, "reason": "Also answered Riya twice", "by": "Asha", "at": "2026-12-26T11:00:00Z"}
      }
    ],
    "strengths": ["Gives a reason for each claim"],
    "improvements": ["Could invite quiet people"],
    "signals": [
      {"code": "speaking_share", "value": 27.4, "unit": "percent", "is_scored": true, "competency": "participation", "score": 5.0, "opportunities": 24},
      {"code": "words_per_minute", "value": 128.0, "unit": "per_minute", "is_scored": false, "competency": null, "score": null, "opportunities": null}
    ],
    "notable_moments": [
      {"line_id": "…", "speaker_id": null, "name": "Rahul", "at": "08:55", "moment": null, "title": "Finds a compromise", "why": "…"}
    ]
  },
  "versions": [{"version": 1, "status": "ready", "overall": 3.8, "band": "good", "model": "…", "prompt_version": "1", "rubric_version": 1, "created_at": "…", "is_current": true}],
  "recordings": [],
  "skipped_recordings": []
}
```

### States

| `state` | Show |
|---|---|
| `waiting` | "The score comes after the interview" |
| `processing` | "AI is scoring the discussion". Ask again every 5 seconds while the page is open |
| `ready` | The report |
| `insufficient_evidence` | "Too little was said for a fair score", with the reason from `coverage`. `score.signals` is there; `overall` and `band` are null. The interview counts alone |
| `failed` | "The discussion could not be scored", with "Score again" and "Leave out". Until then the round has no score |
| `no_consent` | "The candidate did not agree to a score". No buttons |
| 404 | The interview had no group discussion. Hide the whole section |

`marks_hidden: true`: an interviewer has to rate the candidate first. `score` is null and `versions` empty. Show "Rate the candidate to see the score", as with other marks. The transcript and speaking shares are still there.

Show "Score again", "Change" and "Leave out" only when `can_change` is true.

### Codes and words

| Field | Codes |
|---|---|
| `band` | `strong` 4.0 and more, `good` 3.0, `developing` 2.0, `needs_improvement` below |
| `confidence` | `high`, `medium`, `low` |
| `coverage` | `ended_early`, `ended_after_abusive_language`, `too_little_speech`, `too_few_turns`, `muted_for_long`, `no_list_of_points` |
| `flags` | `ai_disagreed`, `no_evidence`, `abusive_language`, `low_confidence` |
| `competencies[].code` | `content`, `reasoning`, `clarity`, `listening`, `initiative`, `teamwork`, `composure`, `participation`. Show `name`, not the code |
| `signals[].unit` | `count`, `seconds`, `percent`, `per_minute`, `words`, `yes_no` (1 is yes) |

| `signals[].code` | Label |
|---|---|
| `speaking_time`, `speaking_share`, `turns` | Speaking time, Share of the discussion, Turns |
| `average_turn`, `longest_turn`, `longest_turn_words` | Average turn, Longest turn, Longest turn in words |
| `invites`, `invite_response` | Asked to speak, Answered when asked |
| `first_contribution`, `spoke_first`, `self_started_turns`, `summarised` | Time to the first contribution, Spoke first, Spoke without being asked, Summed up when asked |
| `interruptions_made`, `interruptions_received`, `point_continued` | Turns of others they cut off, Was cut off, Went on after being cut off |
| `points`, `points_answered`, `repeated_points`, `builds_on_others`, `names_used`, `off_topic_turns` | Points made, Points of others answered, Repeated points, Turns that build on others, Turns with a name, Turns off the topic |
| `words_per_minute`, `fillers`, `long_pauses`, `muted_time`, `typed_messages` | Words per minute, Filler words, Long pauses, Time on mute, Typed messages |

### How to show it

- **Two groups of signals.** Put `is_scored: false` under "For information, not scored". Speaking speed, filler words and pauses must never look like a weakness: a stammer or a second language is not one.
- `is_scored` can be false for a fact that usually counts, when there were too few chances. `opportunities` says how many.
- `value: null` means "not measured". Never show 0.
- **Chart:** one bar for each entry of `speaking`, with a band from `target_share_min` to `target_share_max`. `share` leaves the moderator out.
- **Quotes** are the exact words from speech recognition. Show them as quotes.
- **Say next to the score:** "Scored by AI. Check the quotes before you decide."
- With `needs_review`, mark the competencies that have it.
- When `override` is set, show both: "4.5, changed by Asha (AI: 3.7)", with the reason.

## 5. Play the moment

`moment` is null when that second was not recorded, or the recording is not ready or was deleted. Then show only `at`, which counts from the start of the discussion.

1. On click, `POST /applications/{application_id}/recordings/{recording_id}/link`, as today. The link lives for 5 minutes and each request is written to the audit log, so never ask before the click.
2. Set `currentTime = Math.max(0, offset_ms / 1000 - 2)` after `loadedmetadata`, then play. Two seconds earlier sounds more natural.
3. Keep one player for the page. When the same recording is open and its link still works, only change `currentTime`. After an error, ask for a new link once.

The report has no playback link on purpose: it would end before most people press play.

## 6. The score of the round

`parts` in a step score of `GET /applications/{id}`, or null when no discussion counts:

```json
{"score": 66, "parts": {"interview": 63, "discussion": 76, "discussion_weight": 20}}
```

Show "66 = interview 63 (80 %) + group discussion 76 (20 %)". `discussion: null` means that it is being scored or failed; `score` is null too. Ranking, board, comparison, export and analytics use the whole score by themselves.

The interview counts alone when too little was said, without consent, with weight 0, or when a person left the discussion out. For people without a campaign the score is only shown: `round.is_counted` is false.

## 7. Changes of people

**Change a score.** `PATCH …/competencies/listening`

```json
{"score": 4.5, "reason": "Also answered Riya twice"}
```

`score` is 1 to 5 with one decimal, or null to take a change back. `reason` always has 3 to 1000 characters.

**Leave it out, or count it again.** `PATCH …/counting`

```json
{"is_counted": false, "reason": "The microphone was broken for most of it"}
```

Both return the whole report. Load the application again afterwards, because its score changed.

**Score again.** `POST …/discussion-evaluation`, no body, answers 202 with `{version, status}`. Ask before: "This makes a new score. Your changes stay with the old one. The round has no score until it is ready." If the new try fails, the earlier score comes back by itself. A decision to leave the discussion out stays.

| 409 `data.reason` | When | Show |
|---|---|---|
| `running` | It is being scored | Go on asking for the state |
| `not_ended` | The interview runs | Hide the button until it ended |
| `no_consent` | Older consent | "The candidate did not agree to a score" |
| `not_ready` | Nothing to change yet | Load the report again |
| `nothing_changed` | No change to take back | Load the report again |

422 comes with `data.errors[{field, error}]`. 403: hide the actions.

## 8. Setup of the round

Two new fields of `group_discussion`, in the round setup, in templates and in `setup` of a custom invitation:

| Field | Values |
|---|---|
| `round_weight` | 0 to 50, standard 20. 0: scored and shown, but does not count |
| `competency_weights` | `null` for the standard, or all 8 codes with 0 to 100 that add up to 100 |

Load names, descriptions, levels and standard weights from `GET /discussion-rubric`. HR changes weights only; the rest is the same for everyone, so that scores can be compared. Show the sum while HR types and block saving unless it is 100. The invitation keeps a copy: later changes do not reach people who are invited already.

## 9. Recordings

- `GET /applications/{id}/recordings` has `items` as before, and `skipped[{session_id, reason, at}]`.

| `reason` | Show |
|---|---|
| `turned_off` | "This interview was set up without a recording" |
| `no_consent` | "The candidate did not agree to a recording" |
| `disabled` | "Recording was not available" |
| `too_many_recordings` | "Too many interviews were recorded at the same time" |

The interview itself is complete in all these cases, and also when `items[].status` is `failed`.

- **How long they stay:** `recording_retention_days` in `GET` and `PATCH /organisation` (`settings.read`, `settings.update`), 1 to 365, null for the standard of 30. It counts for recordings made from then on; say so next to the field. Transcripts and scores stay.
- Video is now recorded in 360p, so do not stretch the player.

## 10. Transcript

- `phase`: `gd_opening`, `gd_discussion`, `gd_conclusion`, `interview`, or null in older interviews.
- `is_fixed_line`: a set phrase, such as a time warning. Show it in grey.
- `moment`: play from this line, as in section 5.

**Export.** The file comes inside the JSON answer, like the export of a campaign:

```ts
const { filename, mime_type, content } = answer.data;
const url = URL.createObjectURL(new Blob([content], { type: mime_type }));
const link = Object.assign(document.createElement('a'), { href: url, download: filename });
link.click();
URL.revokeObjectURL(url);
```

`text` has lines such as `[04:32] Nandini: …`. `json` has `entries[{type, at, clock, phase, role, name, text, was_interrupted, interrupted_by, recording_id, offset_ms}]` with `type` `line`, `message` or `event`. The clock counts from the start of the recording, or of the interview without one. Offer both under "Download transcript". Each export is written to the audit log.

## 11. Checklist

1. Section "Group discussion" in the report, with all states of section 4.
2. Chart of speaking shares; signals in two groups.
3. One player that jumps to a moment, for quotes, notable moments and transcript lines.
4. Change, take back, leave out, score again; each with a reason or a question before.
5. Parts of the round score.
6. Weights in the round setup and in templates.
7. Reasons for a missing recording, and days to keep recordings in the settings.
8. Transcript download.

## Verification

Unit tests, and the whole way from the end of a call to the report on an empty local database with a fake AI. **Not done:** scoring with the real AI, a real recording, and all frontend parts.
