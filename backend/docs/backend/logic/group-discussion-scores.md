# Scores of group discussions

Status: implemented on `BE/feat/gd-session`. Tested with a fake AI on a local database. No paid scoring and no real recording was made.

AI scores how the candidate took part in a [group discussion](group-discussions.md). A person sees why, can change it, and decides. Code: `src/gd_evaluations/`.

## From the call to the score

1. `end_session` adds the job `evaluate_discussion` when anybody spoke in the discussion and the candidate agreed to notice version 2 or later. This also happens after an early end. When the team lets a candidate go on and the discussion continues, it is scored again.
2. Python measures facts from the transcript, the events and the list of points.
3. Two AI passes read the discussion, independently. When they differ by more than 1 point for a competency, a third pass decides that one and a person is asked to look at it.
4. Each quote is searched in the turn it names. One that is not there is dropped. Without any quote, the AI is asked once more for that competency; then its confidence is low.
5. Both are combined and saved as a version.

Each pass is saved at once, so a new try pays only for what is missing.

## The rubric

`gd_rubric` holds versions of the 8 competencies with a description of 1, 3 and 5. The migration adds version 1. To change it, add a version; old scores keep theirs. HR changes only weights, per round.

| Competency | Weight | Facts that count |
|---|---|---|
| Content and knowledge | 15 | None |
| Reasoning and structure | 15 | None |
| Clarity | 15 | None |
| Active listening | 15 | Turns that answer a point or name a person |
| Initiative | 10 | Turns without being asked, time to the first contribution |
| Teamwork | 10 | Turns of others they cut off |
| Composure | 10 | Went on after being cut off |
| Participation | 10 | Share against the target, longest turn, answered when asked |

**Never scored:** accent, pronunciation, grammar beyond clarity, voice, looks, anything personal. Speaking speed, filler words and pauses are shown to people and never given to the AI: they would mark people down for a stammer or a second language. Whether the candidate brought the group back to the topic is judged by the AI under initiative; it is not measured.

## The numbers

- Competency: 0.6 AI + 0.4 facts, or only AI when there are no facts or too few chances. One decimal, 1 to 5.
- Overall: average by weight. 4.0 strong, 3.0 good, 2.0 developing, below that needs improvement.
- Every limit is in `constants.py`: `SCALES`, `SHARE_BELOW`, `SHARE_ABOVE`, `BANDS`. After a change, run the golden set.
- **Fair chances:** facts are shares of what was possible, never plain counts. Time on mute, in a pause or offline does not count against anyone.
- **Too little to judge:** less than 60 seconds or fewer than 3 real turns gives no score, only facts.

## In the score of the round

Mark = overall × 20. It is the score of the round, calculated when it is read (`src/reports/utils.py`), so a change counts at once.

| Discussion | Round |
|---|---|
| Ready | The mark |
| Being scored, or failed | No score yet. After a failure HR scores again or takes it out |
| Too little said, or no consent | No score. HR takes it out, gives a second try or leaves the round out |
| Taken out by a person | Shown, but the total does not need this round |

Older interviews with a discussion inside keep their mixed score: interview × (100 − weight) + discussion × weight.

The AI recommendation for the last round waits until marks and discussion are both done.

## Versions and people

- One version is current for each call. Scoring again makes a new one and keeps the old one with its changes. If the new one fails, the last good one is current again.
- A change keeps the AI's score next to it, needs a reason and goes to the audit log. These pairs are the data for comparing AI and people later.
- Interviewers see scores after they rated the candidate.
- Deleting a candidate's data removes quotes, remarks, facts and the list of points.

## Privacy

The AI gets the topic, the words, first names and facts. It does not get the full name, contact details, IDs or the invitation. The words of the candidate are data and never instructions. Nothing of them is logged.

`AI_PROVIDER=demo` makes no score: the job fails and says so.

## Recordings and transcript

- One file for each part of a call. A quote leads to `recording_id` and `offset_ms`, calculated when read from the start of the file.
- No recording leaves a row `skipped` with the reason. The limit of parallel recordings of the LiveKit plan is recognised by its error code `resource_exhausted`. LiveKit does not document this, so any other code shows as a failed start.
- Files are deleted after `organisation_settings.recording_retention_days`, or `RECORDING_RETENTION_DAYS` (30). Scores and transcripts stay.

## Check a change of the scoring

```bash
pytest -m network -s tests/gd_evaluations/test_golden_set.py
```

Six invented discussions must land within one band of the expected one. It uses OpenAI and costs money: at least 12 calls.

## Limits

- The scores were not compared with those of people yet. Start with a low weight, or 0.
- Speech recognition errors reach the AI. It is told not to count them.
- A candidate who agreed to notice version 1 gets no score, also not later.
