# Group discussions with AI participants

Status: implemented. No live call and no paid request was made for the separate round.

It is a round of its own (`group_discussion`): one candidate discusses a topic with 2 to 5 AI participants and an optional AI moderator. Other candidates are never in it, and an AI interview has no discussion. It is one call with one attempt and one credit, at a time that the team offers. How it is scored: [scores of group discussions](group-discussion-scores.md).

## From setup to call

| Step | What happens |
|---|---|
| Topic bank | `gd_topic` holds Verviq's topics (no organisation) and each organisation's own ones. Nobody sees the topics of another organisation |
| Round | `campaign_step.content` of the round, saved with `PUT /rounds/{id}/content`. Copies of a job take it along |
| Invitation | Made when the time is set. **The topic and all settings are copied into the invitation**, so later edits change nothing. HR can choose another topic for one person |
| First join | `interview_plans/service.py` makes a plan with only this discussion and no interviewers. `group_discussions/utils.py` fills what HR left out |

**Time.** The minutes of the round are the length: 5 to 20. With extra time it is longer, up to 20 minutes.

**People.** HR chooses the number, names, voices (accent and gender), tone and extra instructions. The side, personality, how much they talk and what they know are fixed for each place in the group (`DEFAULT_PEOPLE`): the first is for and the second against the topic. The target share of the candidate is the standard of the voice agent. Nobody is called like the candidate. The invitation decides the result, so the page before the call shows the same names as the call.

**Extra time.** AI participants never cut in on a candidate with extra time, whatever HR chose.

**Text-only candidates** cannot take it, because it has no written form. The team leaves the round out for them.

## Who speaks next

`voice_agent/discussion/floor.py` decides in plain Python. A model only writes the words. In this order:

1. The candidate always comes first. Someone answers what they said, best of all the person they spoke to.
2. Time: a warning 2 minutes before the end, the conclusion in the last minute.
3. Back to the topic, at most once a minute.
4. Invite the candidate: after 45 s of silence (setting), or earlier when their share is far too low. At most once a minute, with one friendly reminder.
5. When the candidate has far more than the target share, someone asks to hear the others.
6. Otherwise a score: who was asked, the other side, who was quiet, personality. Nobody speaks twice in a row.

AI participants cut each other off at most once in 45 s, only after 8 s, and never the moderator. The candidate can stop anyone.

## Sounding real

- The next turn is written and spoken into memory while the current one is still playing. It is used unless the candidate came in.
- Only words stop an AI, never a sound: with steady noise, LiveKit would pause every voice until the room is quiet. After a "hmm" it goes on with the rest.
- The candidate's speaking time runs from their first to their last word, so noise does not count as speech.
- Points that were made are kept in a ledger. A prepared turn that repeats one is written again.
- An AI that was cut off keeps its unfinished point and can come back to it.

## Mute

LiveKit's track state is the truth, never a message from the page.

| Situation | Reaction |
|---|---|
| Muted when someone asks them | "Rahul, I think you're on mute", instead of the question again |
| Still muted | One more reminder. Then the discussion goes on, without more invitations |
| Unmuted after that | "We can hear you now", and 6 s of room for them |
| Talks while muted | The page notices it and says so with `candidate.speaking_while_muted`. Someone mentions it |
| No microphone | "We can't hear you" |

Being muted is counted apart and is never "did not answer".

## What is saved

- Every line with who spoke and who cut in. Only words that were really heard are saved.
- Events of type `discussion`, for a person to read.
- With each line, its round, its phase, whether it is a set phrase, and the long pauses between words.
- `voice_session.discussion_ledger`: every point, who made it in which line, who answered it, and what was repeated or off the topic.
- `voice_session.discussion_summary`: speaking time, share, interruptions, invitations, points. Deleting the candidate's data clears it.

The assessment of the interview does not read any of it.

## When something breaks

A checkpoint after each turn lets another agent go on in the same part. If the model gives nothing, a fixed line is said. End, abuse after one warning, the pause limit and leaving end the whole call, as in an interview.

## Limits

- Deepgram counts one stream for each open voice: about 7 discussions at the same time with 6 voices on 45 streams. `GD_WARM_VOICES` lowers it.
- Only one person speaks at a time. Real overlap is not built.
- The latency targets are not measured yet: they need a live call.
