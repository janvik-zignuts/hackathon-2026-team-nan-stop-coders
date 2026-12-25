# Verviq backend

FastAPI backend of Verviq, and the voice agent that holds the live interviews.

- Rules for everyone who changes code here: [AGENTS.md](AGENTS.md)
- Frontend integration notes: [docs/frontend/api-integration-index.md](docs/frontend/api-integration-index.md)

## Setup

Python 3.12 and PostgreSQL are needed.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # then fill in the values
alembic upgrade head
uvicorn src.main:app --reload
```

`SECRET_KEY` needs at least 32 characters, otherwise the API does not start.

## Live interview voice agent

The full guide to the workflow, processes and settings is [voice interviews](docs/backend/logic/voice-interviews.md). Where this page differs, that guide is right.

The agent joins a LiveKit room, speaks with the candidate as two or three interviewers, and saves every question, answer and turn. The agreement with the other parts of Verviq is the [live interview contract](docs/verviq-live-interview-contract.md).

### How it works

```mermaid
flowchart LR
    B[Browser] <-- audio --> L[LiveKit room]
    L <-- audio --> A[Voice agent]
    A -- speech to text, voices --> D[Deepgram Flux]
    A -- one call for each reply --> O[OpenAI]
    A -- plan, questions, answers --> I[/internal API/]
    I --> P[(PostgreSQL)]
```

The agent is a separate process in `voice_agent/`. It never opens the database, and `src/` never imports it.

**Plain Python runs the interview; the language model only chooses words.**

| File | Role |
|---|---|
| `orchestrator.py` | Decides what happens next: rounds, time, follow-ups, silence, ending. No network or audio |
| `runner.py` | Carries this out in the call, and handles interruptions, rejoining and latency |
| `turn_call.py` | The one model call for each reply. It streams the decision first and the words to say last |
| `lines.py` | The fixed lines, each in several wordings |
| `guardrails.py` | Local check that answers obvious lines without the model, and a filter on everything the model says |
| `agents.py` | The interviewers: voice, tone and personality |
| `prompts.py` | Everything the model is told, in one file |
| `timeline.py`, `report.py` | Measure every step of a reply, and show where the time went |
| `discussion/`, `call.py` | The group discussion before the interview, and the change to the interview. See [group discussions](docs/backend/logic/group-discussions.md) |
| `openai_client.py`, `speech_to_text.py` | The OpenAI and Flux clients, with that measuring added |
| `recorder.py`, `plan_source.py` | Write to and read from the internal API |
| `main.py`, `config.py`, `contract.py` | Process, settings, and the models of the contract |

- All interviewers share one session and one audio track, so a handover needs no reconnection.
- Records go through a queue and are retried, so a slow backend never delays speech. What cannot be sent is kept in a journal in `.interview-records/` and sent later.
- `.interview-records/` holds candidate answers. Git ignores it. Delete it when you no longer need it.

### Settings

Put them in `.env`. `.env.example` lists all of them.

| Setting | Meaning |
|---|---|
| `LIVEKIT_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET` | From the LiveKit Cloud project settings. Used by the API and the agent |
| `DEEPGRAM_API_KEY` | Agent only |
| `OPEN_AI_API_KEY` | The agent and the worker. The agent also reads the older name `OPEN_AI_KEY`, the worker does not |
| `INTERNAL_SERVICE_TOKEN` | The same long random value for the API and the agent. While it is empty, `/internal` refuses everything |
| `BACKEND_INTERNAL_URL` | Where the agent finds the API |
| `PLAN_SOURCE` | `http` (default), or `fixture` to use the sample plan for every interview |
| `RECORDER` | `http` (default), or `local` to write only to `.interview-records/` |
| `GD_FIXTURE` | `true` uses the sample group discussion in console mode and with `PLAN_SOURCE=fixture` |

### Run it

```bash
pip install -r requirements-dev.txt     # requirements-agent.txt is enough to only run it
```

**Console mode** uses the microphone and speakers of your computer and the sample plan. It needs no backend, browser or database:

```bash
python -m voice_agent.main console
```

It prints the microphone it uses. A virtual default input, such as an aggregate device, is replaced by a real one, first of all the headset you are listening with. Connect a Bluetooth headset before you start the console. To choose yourself:

```bash
python -m voice_agent.main console --list-devices
python -m voice_agent.main console --input-device 1
```

The sample **group discussion** has a moderator and three participants. Use headphones:

```bash
GD_FIXTURE=true python -m voice_agent.main console
python -m voice_agent.report
```

**Development mode** joins LiveKit rooms. Start the agent before you open a room:

```bash
python -m voice_agent.main dev
uvicorn src.main:app --reload           # second terminal
python -m scripts.worker                # third terminal: recordings, assessments, no-shows
```

The candidate then opens an invitation link. There is no development endpoint without a login any more. See the [frontend guide](docs/frontend/integrations/2026-12-25-voice-interview-initial.md).

The sample interview is always saved to `.interview-records/`, never to the database.

### Tests

```bash
pytest                                                 # no network, no costs
pytest -m network -s tests/voice_agent/test_turn_call.py   # red-team set; uses OpenAI and costs money
SIM_RUNS=1 pytest -m network tests/voice_agent/test_gd_simulation.py   # simulated candidates; uses OpenAI and costs money
pytest -m network -s tests/gd_evaluations/test_golden_set.py   # scores of six invented discussions; uses OpenAI and costs money
ruff check voice_agent tests && mypy voice_agent
```

`SIM_RUNS` is the number of discussions for each of the 5 types of candidate. Start with 1; 10 is the full check. It uses no voices.

Tests of the internal API need an empty local database with `test` in its name. Without it, they are skipped:

```bash
TEST_DATABASE_URL=postgresql+asyncpg://user@localhost/agent_test pytest
```

The tests of discussion scores, `tests/gd_evaluations`, need the tables from the migrations. Run `DATABASE_URL=<the same address> alembic upgrade head` on that database first.

### Score of the group discussion

The worker scores a group discussion after the call. `GD_SCORING_MODEL` chooses another model than `OPEN_AI_MODEL`. Run the golden set after every change of the instructions, the rubric or the limits. Rules: [scores of group discussions](docs/backend/logic/group-discussion-scores.md).

### Latency

What happens after the candidate stops talking:

1. Flux sends an early signal, and the model call starts. Nothing is said yet.
2. Flux confirms the end of the turn. If the candidate went on instead, the early call is thrown away.
3. The orchestrator checks the model's decision before any word is spoken.
4. The agent says a few words about the answer, and the next question exactly as it is in the plan, in one speech.

If the model is later than `TURN_TIMEOUT_MS`, a fixed line and the planned question are used. Obvious lines, such as "what's my score", never wait for the model.

Every interview writes a timeline to `.interview-records/`. It holds times and labels, never what was said:

```bash
python -m voice_agent.report            # the latest interview, or pass a file or a server log
```

The report compares the run with the targets: a reply within 1.0 s (median) and 1.6 s (p95) after the end of the turn, and handovers within 1.2 s. A group discussion has its own part with its own targets: silence between AI turns 500 ms (median) and 900 ms (p95), an answer to the candidate within 1.0 s (median), an AI that stops within 300 ms, and at least half of the turns prepared. It also shows how long everyone spoke.

**Tuning.** These use paid services:

```bash
python -m voice_agent.compare_models    # does not match the current agent yet
python -m voice_agent.tune_turns        # which Flux settings cut off people who pause
```

| Setting | Effect |
|---|---|
| `OPENAI_MODEL_LIVE` | The model for every live call |
| `TURN_TIMEOUT_MS` | How long to wait for it |
| `FLUX_EOT_THRESHOLD` | Lower replies sooner, but can cut off a pause to think |
| `FLUX_EOT_TIMEOUT_MS` | The longest silence before a turn ends, whatever the threshold says |
| `FLUX_EAGER_EOT_THRESHOLD` | Lower starts the model earlier, but makes more calls that are not used. `0` turns it off |
| `NOISE_LIMIT_S` | How long steady noise can keep the silence timer from running |
| `GD_INTERRUPTION_MIN_DURATION_S` | Group discussion: how long a sound must last before an AI stops. Lower stops sooner, but also for a cough |
| `GD_FALSE_INTERRUPTION_S` | Group discussion: after a sound without words, the AI goes on after this time |
| `GD_UTTERANCE_TIMEOUT_MS` | Group discussion: how long to wait for the words of a turn before a fixed line is said |
| `GD_WARM_VOICES` | Group discussion: voices with an open connection. Fewer uses fewer Deepgram streams, but the first word can come later |
| `UNCLEAR_SPEECH_S` | Sound without a word for this long makes the agent say that it cannot hear the candidate clearly, once per question. `0` turns it off |

The silence steps are in the live plan. See the full guide.

### Deploy to LiveKit Cloud

```bash
brew install livekit-cli
lk cloud auth                           # once, in the browser
scripts/deploy_agent.sh us-east         # the region cannot be changed later
lk agent logs voice_agent > agent.log   # start before an interview, Ctrl+C after it
python -m voice_agent.report agent.log
```

- The script uploads only the agent's files and its own settings. It never uploads `.env`.
- The agent calls Deepgram and OpenAI itself, so it needs both keys on LiveKit, which stores them encrypted. To add them yourself, deploy with `SKIP_API_KEYS=true` and then run `lk agent update-secrets --secrets-file FILE voice_agent`. Until then, the agent cannot start.
- The deployed agent is called `verviq-interviewer-cloud`. Set `LIVEKIT_AGENT_NAME` to that name for the API to use it. Local agents keep the default name.
- Without `DEPLOYED_BACKEND_URL`, it runs only the sample interview. With it, the agent reads plans from that backend and saves there.
- On the free plan, an idle agent is shut down. The next candidate can wait 10 to 20 seconds for it.

### Troubleshooting

| Problem | What to check |
|---|---|
| The agent does not start | It prints the names of keys that are missing or contain a long dash (—) from copying |
| The agent does not join | It must run before the room is opened, with the same LiveKit project as the API. A room that was opened without an agent stays empty for up to 10 minutes: use a new one |
| The agent joins but is silent | `DEEPGRAM_API_KEY`, and "Enable sound" in the browser. Look for `tts` errors in the log |
| It does not hear the candidate | Microphone permission. It works only on `https://` or `http://localhost` |
| It interrupts itself | Echo from loudspeakers. Use headphones, or raise `INTERRUPTION_MIN_DURATION_S` and `INTERRUPTION_MIN_WORDS` |
| It cuts off people who pause | Raise `FLUX_EOT_THRESHOLD` and `FLUX_EOT_TIMEOUT_MS`. `tune_turns` shows the effect |
| It often says only "Got it." and never asks follow-ups | The model is too late. Look for `TIMEOUT` in the report, and raise `TURN_TIMEOUT_MS` |
| 401 from Deepgram or OpenAI | Paste the key again. For OpenAI, also check that the project may use the model and has credit |
| 401 from `/internal` | `INTERNAL_SERVICE_TOKEN` differs, or is empty in the API |
| `interview_not_started` event | The plan was missing or not valid, or the API could not be reached. The event's `detail` says why |
| New calls wait or fail while others run | The limit on simultaneous sessions of the LiveKit plan. Check the project's usage, and end old rooms |

### Known limits

- If the agent process stops in the middle of an interview, another agent goes on from the last checkpoint.
- `compare_models.py` and most files in `tests/` were written for the older agent and do not match the current code yet.
- Speech recognition is English only, so Hinglish can be written down wrongly.
- The Docker image runs only the API. The agent needs its own process and is not deployed yet.

## Proctor worker

Looks at the candidate's camera when HR ticked "Enable proctoring" and the candidate agreed. Rules, limits and tuning: [camera checks and live view](docs/backend/logic/proctoring.md).

It is a process of its own in `proctor_worker/`, so it cannot slow down the voice agent. It joins the room as an unseen normal participant, not as a LiveKit agent, and never opens the database. It needs a host with a steady processor; it cannot run on the LiveKit agent deployment.

**Settings:** `REDIS_URL` for the API, `scripts.worker` and this worker, all with the same Redis. The worker also needs `LIVEKIT_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET`, `INTERNAL_SERVICE_TOKEN` and `BACKEND_INTERNAL_URL`. The `PROCTOR_*` values in `.env.example` are optional.

**With Docker**, which also makes the models. The first build downloads PyTorch, so it takes a while:

```bash
docker build -f proctor_worker/Dockerfile -t verviq-proctor .
docker run --env-file .env verviq-proctor
```

**On your computer**, in an environment of its own, because its packages are large:

```bash
python3.12 -m venv .venv-proctor
.venv-proctor/bin/pip install -r requirements-proctor.txt
.venv-proctor/bin/python -m proctor_worker.main
```

The two models have to be in `proctor_worker/models/`. Git ignores them. To make them:

```bash
.venv-proctor/bin/python -m proctor_worker.fetch_face_model
python3.12 -m venv .venv-export
.venv-export/bin/pip install -r proctor_worker/requirements-export.txt
.venv-export/bin/python proctor_worker/export_detector.py proctor_worker/models
```

**Try it on a video** without LiveKit, Redis or the API. It prints each event and the time of each stage:

```bash
.venv-proctor/bin/python -m proctor_worker.replay clip.mp4 --save pictures
```

**Capacity:** `PROCTOR_MAX_SESSIONS_PER_WORKER` interviews for each process, 4 by default. Start more processes for more. When the log shows an average near 330 ms, lower it or raise `PROCTOR_OBJECTS_EVERY`.

**Licences:** RF-DETR Nano and MediaPipe are Apache-2.0. Do not replace the detector with Ultralytics YOLO without a paid licence: it is AGPL-3.0.
