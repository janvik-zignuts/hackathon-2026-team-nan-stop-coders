# Group discussion with AI participants: initial

- **Date:** 2026-12-26
- **Status:** backend and voice agent implemented on `BE/feat/gd-session`; not merged or deployed. **Nothing of it is built in the frontend yet**
- **Breaking changes:** none. A page that knows nothing about it still works
- **Before use:** `alembic upgrade head` (`a7d4c1f8e362`), (up to `b8e5d2a9f473` for scores), then `python -m scripts.seed` for 20 topics
- **Rules:** [group-discussions.md](../../backend/logic/group-discussions.md) · **Room messages:** [live contract](../../verviq-live-interview-contract.md) · **The call itself:** [voice interviews](2026-12-25-voice-interview-initial.md)

One candidate discusses a topic with 2 to 5 AI people and an AI moderator, by voice. It is the **first part of the interview call**: the same link, consent, room and end. There is no second join.

The mock pages in `src/features/discussions` are for groups of 3 to 6 humans. That is another feature: do not connect them to this one.

## 1. The whole flow

```mermaid
sequenceDiagram
    actor HR
    actor C as Candidate page
    participant API
    participant LK as LiveKit room
    participant AI as Voice agent
    HR->>API: PUT /rounds/{id}/interview-setup (group_discussion)
    HR->>API: POST /applications/{id}/voice-invitation
    API-->>HR: url and code, once
    C->>API: POST /public/interview-invitations/open
    C->>API: GET /candidate/voice-interview (discussion: topic, people)
    C->>API: POST /candidate/voice-interview/consent
    Note over C: Microphone and speaker test
    C->>API: POST /candidate/voice-interview/session
    API-->>C: url, token
    C->>LK: connect, publish microphone
    AI->>LK: joins, one audio track
    C->>LK: candidate.ready
    AI->>C: discussion.state_changed
    loop The discussion
        AI->>C: voice, captions, discussion.speaker_changed
        C->>AI: voice (stops whoever speaks)
    end
    AI->>C: discussion.completed, next: interview
    AI->>C: interview.question_started ... as today
    AI->>C: interview.completed
```

Base path `/api/v1`. Answers are `{status_code, message, data}`. Refusals carry a code in `data.reason`; wrong fields come as 422 with `data.errors[{field, error}]`.

## 2. HR: topics and voices

Login cookie, organisation of the session. Reading: `group_discussions.read` or `campaigns.read`.

| Method and path | Permission | Purpose |
|---|---|---|
| `GET /discussion-topics` | read | Own topics first, then Verviq's. Filters `owner` (`own`, `verviq`), `category`, `field`, `level`, `search`, `page`, `page_size` |
| `POST /discussion-topics` | `group_discussions.create` | Add an own topic. 409 when the organisation has the title already |
| `PATCH /discussion-topics/{id}` | `group_discussions.manage` | Send only what changes. 404 for Verviq's topics |
| `DELETE /discussion-topics/{id}` | `group_discussions.manage` | 404 for Verviq's topics |
| `GET /discussion-voices` | read | `voices[{code, label, gender, accent}]` and `standard`, a complete setup to start the form with |

Show "Edit" and "Delete" only when `owner` is `own`.

This is the same `GET /discussion-topics` as in [campaign flow change 12](2026-12-26-campaign-flow-change-12.md), for both kinds of discussion. It now has `owner` and `category` too, own topics come first, and its operation ID is `list_available_discussion_topics`.

**Two features have the name "group discussion".** The **round kind** `group_discussion` of change 12 is for several candidates with each other, and candidates cannot take it yet. This guide is about one candidate with AI people, as the first part of an **AI interview** round. Name them differently on the page, for example "Group discussion (candidates)" and "AI group discussion in the interview".

```json
{"title": "Should support teams work at weekends?", "description": "Background for the group", "category": "business", "field": null, "level": "medium", "minutes": 10}
```

`category`: `business`, `technology`, `social`, `current_affairs`, `abstract`, or null. The admin page keeps `/platform/discussion-topics`. It now has `category` too, and lists only Verviq's topics. Its hint "nothing uses them yet" is no longer true.

## 3. HR: the round

`PUT /rounds/{step_id}/interview-setup` has a new optional field `group_discussion`, next to `interviewers` and `resume_percent`. Permission `campaigns.update`.

| You send | Result |
|---|---|
| The field with an object | Saved. A change removes the approval of the round, as with other changes |
| The field with `null` | The discussion is removed |
| No such field | The saved one stays |

**Careful with templates:** saving a template replaces all its rounds. There, send `group_discussion` back as you received it, or it is lost.

```json
{
  "topic_source": "bank",
  "topic_id": "0f0c…",
  "format": "free_flow",
  "minutes": 10,
  "conclusion": "candidate_summarises",
  "moderator": {"name": "Ishaan", "voice": "naveen", "tone": "neutral"},
  "participants": [
    {"name": "Nandini", "voice": "nandini", "stance": "for", "personality": "assertive"},
    {"name": "Arjun", "voice": "rajesh", "stance": "against", "personality": "analytical"},
    {}
  ]
}
```

Everything has a default. `{"topic_source": "choose_at_plan"}` alone is a good discussion with a moderator and 3 people.

| Field | Values (first = default) |
|---|---|
| `topic_source` | `choose_at_plan` (HR chooses for each candidate), `bank` (needs `topic_id`), `fixed` (needs `topic`) |
| `topic`, `brief` | Up to 200 and 1500 characters |
| `category` | `business` and the others above |
| `format` | `free_flow`, `structured` (everyone gives a short opening first) |
| `minutes` | 10; 5 to 20. **Part of the minutes of the round.** At least 5 must stay for the interview |
| `conclusion` | `candidate_summarises`, `moderator_summarises`, `none` |
| `moderator` | An object; `null` for no moderator |
| `candidate_stance` | `free`, `assigned_for`, `assigned_against` |
| `target_share_min`, `target_share_max` | 25 and 35 percent; 5 to 80 |
| `invite_after_seconds` | 45; 15 to 180 |
| `may_interrupt_candidate`, `interrupt_candidate_after_seconds` | `true`, 60; 30 to 300 |
| `participant_count` | 3; 2 to 5. Only used when `participants` is empty |
| `participants[]` | Empty, or 2 to 5. Each may be `{}` |
| … `tone` | `friendly`, `neutral`, `formal`, `passionate` |
| … `stance` | `for`, `against`, `neutral`, `devils_advocate` |
| … `personality` | `assertive`, `balanced`, `reserved`, `analytical`, `emotional` |
| … `verbosity`, `interrupt_tendency`, `knowledge` | `short`/`medium`/`long`; `low`/`medium`/`high`; `basic`/`informed`/`expert` |
| … `instructions` | Up to 500 characters |
| `round_weight`, `competency_weights` | 20 and null: how the score counts. See [scores of the discussion](2026-12-26-gd-scoring-recording-initial.md) |
| `allow_one_sided` | `false`: someone must be for and someone against |

422 for: two people with the same name or voice, only one participant, a missing side, `body.group_discussion.minutes` (no time left), `body.group_discussion.topic_id` (topic does not exist).

Form advice: start with topic, minutes, number of people and moderator. Put the rest under "More settings". Show "10 of 30 minutes. 20 stay for the interview".

## 4. HR: the invitation

`POST /applications/{id}/voice-invitation` has a new optional field `group_discussion`. Without it, the round decides.

```json
{"group_discussion": {"choice": "use_round", "topic_id": "0f0c…"}}
```

| `choice` | Meaning |
|---|---|
| `use_round` (default) | As the round says. Without a campaign: none |
| `off` | None for this person |
| `custom` | Send `setup`, the object from section 3. The way for people without a campaign |

`topic_id`, or `topic` with `brief`, replaces the topic for this person.

| 409 `data.reason` | Show |
|---|---|
| `topic_needed` | Open the topic picker. The round says that HR chooses each time |
| `topic_not_found` | The topic was deleted. Choose another |
| `discussion_too_long` | At least 5 minutes must stay for the interview |

`invitation.group_discussion` in the answer is the final copy with its topic, or null.

## 5. Candidate: before the call

`GET /candidate/voice-interview` has a new field `discussion`, or null:

```json
{
  "topic": "Is a four-day work week practical for most companies?",
  "brief": "Some companies tried four days with the same pay …",
  "minutes": 10,
  "format": "free_flow",
  "conclusion": "candidate_summarises",
  "candidate_stance": "free",
  "people": [
    {"name": "Ishaan", "is_moderator": true, "is_ai": true},
    {"name": "Nandini", "is_moderator": false, "is_ai": true}
  ]
}
```

- `minutes` of the interview already contains these minutes. Do not add them.
- Show topic, background and names with an "AI" label. Suggest headphones, and say: "You can speak at any time. You do not have to wait."
- With `candidate_stance` `assigned_for` or `assigned_against`, say which side they take.
- The consent notice says that everyone else is AI and that AI scores the discussion. Show it as it comes.

Consent, computer test and joining do not change.

## 6. The live call: WebRTC

Use the existing room page (`useRoomConnection`, `mediaStore`, `usePublishedDevice`). It already does the points below; they matter more in a discussion.

| Point | Why |
|---|---|
| `POST …/session`, then `room.connect(url, token)`. After a lost connection call it again for a new token | A token connects for 10 minutes. The same session goes on |
| `room.startAudio()` inside the click on "Join" | Browsers block sound without a click. Offer "Enable sound" when `room.canPlaybackAudio` is false |
| Microphone with `echoCancellation`, `noiseSuppression`, `autoGainControl` | Without it, the AI hears itself and stops talking |
| Publish the microphone also when it is muted | The agent then knows "muted" from "no microphone" |
| Mute with `track.mute()`, never by unpublishing | The mute reminder depends on it |

**There is one AI participant in the room and one audio track** for all AI people. Do not make a tile for each LiveKit participant. The tiles come from `discussion.state_changed`, and the speaking one from the attributes.

### State: attributes of the agent

They are right at any time, also after a reload. Use them first, and events for what happens once.

| Attribute | Use |
|---|---|
| `verviq.stage` | `discussion` or `interview`: which screen. Missing in a call without a discussion |
| `verviq.gd.phase` | `opening`, `opening_statements`, `discussion`, `conclusion` |
| `verviq.gd.topic` | Topic |
| `verviq.gd.speaker_id` | Tile that speaks or spoke last. Ring only while `lk.agent.state` is `speaking` |
| `verviq.gd.is_moderator` | `"true"` or `"false"`, as text |
| `verviq.display_name` | Name for the captions, as today |

### Messages: topic `verviq.events`

Same envelope as today. Add these types to `roomEvents.ts`; until then they are ignored.

| From the agent | Payload | Page does |
|---|---|---|
| `discussion.state_changed` | `{phase, topic, brief, format, candidate_stance, duration_s, time_left_s, has_interview_next, participants[{participant_id, display_name, is_moderator, is_ai}]}` | Draw the screen. Comes after `candidate.ready` |
| `discussion.speaker_changed` | `{speaker_id, display_name, is_moderator}` | Move the ring |
| `discussion.candidate_invited` | `{speaker_id}` | "Nandini is asking you", highlight the own tile |
| `discussion.mute_reminder` | `{reason}`: `muted`, `no_microphone` | Section 7 |
| `discussion.completed` | `{has_finished, next}`: `interview` or `end` | "The interview starts now", or wait for `interview.completed` |

`interview.state_changed` has `phase: "discussion"` and `question: null` meanwhile. It and `interview.timer_sync` have an extra `discussion_time_left_s`: show that one. `time_left_s` is for the whole call.

Captions are LiveKit's `lk.transcription`, as today. Pause, end, chat and page visibility use the same messages as in the interview. A chat message counts as a contribution to the discussion; send it with `question_id: null`.

## 7. Mute, as in a real call

| Situation | AI says | Page shows |
|---|---|---|
| Muted, and someone asks them | "Rahul, I think you're on mute." | `mute_reminder` `muted`: banner "You are on mute" with "Unmute", until they unmute |
| Still muted | One more reminder, then the others go on | The banner stays |
| They unmute | "We can hear you now, go ahead." | Hide the banner |
| They talk while muted | Someone mentions it | At once, without waiting for the AI: "You are talking, but your microphone is off" |
| No microphone | "We can't hear you" | `no_microphone`: the existing device help |

The agent reads the mute state from the LiveKit track. **Send no message for mute and unmute.** Never unmute by yourself: only a click may do it.

**Talking while muted** is the only thing the agent cannot know. A muted track delivers silence, so listen to a **clone** of it. Nothing leaves the computer except one empty message.

```ts
const LOUD = 0.03; // RMS. Try it with real microphones
const TALKING_MS = 700;
const TELL_EVERY_MS = 20_000;

/** Calls `onTalking` when somebody speaks although the microphone is off. */
export function watchMutedMicrophone(track: MediaStreamTrack, onTalking: () => void) {
  const copy = track.clone();
  copy.enabled = true; // The original stays muted
  const context = new AudioContext();
  const analyser = context.createAnalyser();
  analyser.fftSize = 1024;
  context.createMediaStreamSource(new MediaStream([copy])).connect(analyser);
  const samples = new Float32Array(analyser.fftSize);
  let loudMs = 0;
  let toldAt = -TELL_EVERY_MS;

  const timer = setInterval(() => {
    analyser.getFloatTimeDomainData(samples);
    const rms = Math.sqrt(samples.reduce((sum, x) => sum + x * x, 0) / samples.length);
    loudMs = rms > LOUD ? loudMs + 100 : Math.max(0, loudMs - 50);
    if (loudMs >= TALKING_MS && performance.now() - toldAt > TELL_EVERY_MS) {
      toldAt = performance.now();
      loudMs = 0;
      onTalking();
    }
  }, 100);

  return () => {
    clearInterval(timer);
    copy.stop();
    void context.close();
  };
}
```

Run it only while `verviq.stage` is `discussion`, the microphone is muted and the interview is not paused. `onTalking` shows the hint and sends:

```ts
tell({ type: 'candidate.speaking_while_muted', payload: {} });
```

- The browser keeps showing its microphone symbol, because the clone is open. Tell candidates: "While you are on mute, only your browser listens, to remind you. Nothing is sent."
- Without headphones, the AI voices can reach the microphone. Do not count while `lk.agent.state` is `speaking`, unless echo cancellation is known to work.
- Stop the clone when they unmute or leave.

## 8. The screen

- **Top:** topic, time left of the discussion, "Recording" as today.
- **Tiles:** one for each entry of `participants`, with name, "AI" and "Moderator", and a ring while speaking. Never a stance: the API does not send it, so do not guess it.
- **Own tile:** level meter, mute state, "They are asking you".
- **Below:** captions, microphone, chat, pause, end.
- **Phases:** `opening` "Introduction", `discussion` "Discussion", `conclusion` "Last words".
- **Accessibility:** do not show the speaker only by colour. Put the mute banner in a `role="alert"`.

| Moment | Screen |
|---|---|
| `verviq.stage` becomes `interview` | Change to the interview screen in the same room. Do not connect again. Keep the microphone as it is |
| `interview.completed` / `verviq.ended` | The result screen as today. "End", abuse and the pause limit during the discussion end the whole call |
| Connection lost | As today: the time stops, 180 s to come back |
| Agent restarts | Attributes and `discussion.state_changed` come again |

## 9. HR: after the call

`GET /voice-interviews/{id}/transcript`:

- Each line has `part` (`discussion`, `interview`), `speaker_id` (null for the candidate) and `interrupted_by`: the name of who cut in, empty for the candidate, or null.
- `discussion`, or null:

```json
{
  "is_scored": true,
  "topic": "Is a four-day work week practical for most companies?",
  "duration_s": 602,
  "has_finished": true,
  "speakers": [{"speaker_id": "candidate", "name": "Rahul", "is_moderator": false, "speaking_s": 148.2, "share": 27.4, "turns": 9, "interruptions_made": 2, "interruptions_received": 1}],
  "invites": 1,
  "unanswered_invites": 0,
  "muted_reminders": 1,
  "candidate_points": [{"label": "Smaller teams cannot cover every day", "speaker_id": "candidate", "side": "against", "rebutted_by": ["…"]}],
  "responded_to": [],
  "candidate_summarised": true
}
```

`is_scored: true` means that there is a score, or will be soon: see [scores of the discussion](2026-12-26-gd-scoring-recording-initial.md). False in older interviews: show "Not scored". Show mute reminders apart from unanswered invitations: being on mute is not a weakness. `share` leaves the moderator out.

`GET /voice-interviews/{id}/events` has the new type `discussion`: `phase_change`, `time_warning`, `candidate_invited`, `candidate_unresponsive`, `candidate_muted_when_invited`, `cut_in`, `off_topic_redirect`.

## 10. Checklist

1. Topics page for HR, and `category` on the admin page.
2. "Group discussion" in the setup of the interview round, and in templates.
3. Topic choice in the invitation, and the three reasons for 409.
4. Topic and people before the call.
5. New types in `roomEvents.ts`; `candidate.speaking_while_muted` in `PageEvent`.
6. Discussion screen by `verviq.stage`; tiles from `state_changed`.
7. Mute banner, and talking while muted.
8. Change to the interview without a new connection.
9. Transcript in two parts, with the facts of the discussion.

## 11. Try it by hand

Start API, worker and `python -m voice_agent.main dev`, and use headphones. This uses paid services.

| Do | Expect |
|---|---|
| Say nothing for a minute | Someone asks you by name |
| Start to speak while an AI speaks | It stops at once, and the next one answers you |
| Say only "hmm" | The AI goes on |
| Mute, then wait to be asked | "You're on mute", and the banner. Unmute: "We can hear you now" |
| Talk while muted | Hint at once; someone mentions it |
| Refuse the microphone | Device help, and "We can't hear you" |
| Reload the page | Same topic, tiles and time |
| Pause, then go on | Time and voices stop, then go on |
| Let the time run out | Warning, conclusion, then the interview in the same room |
| End during the discussion | A goodbye, then the end of the whole call |

## Verification

Unit tests of the agent, the setup and the plan; the migration up, down and up; and setup, invitation, plan, records, transcript and data deletion on an empty local database. **Not done:** a live call, the frontend parts above and the code sample in a browser.
