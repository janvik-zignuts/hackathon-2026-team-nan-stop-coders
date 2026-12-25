"""The interview agent process. Start it with `python -m voice_agent.main dev`."""

import asyncio
import json
import logging
from pathlib import Path
from typing import Any

import httpx
from livekit.agents import (
    NOT_GIVEN,
    AgentServer,
    AgentSession,
    AgentStateChangedEvent,
    CloseEvent,
    CloseReason,
    JobContext,
    JobProcess,
    UserInputTranscribedEvent,
    UserStateChangedEvent,
    cli,
)
from livekit.agents.voice.room_io import RoomOptions
from livekit.plugins import silero

from livekit import rtc
from voice_agent.agents import InterviewerAgent, build_agents
from voice_agent.config import AgentSettings, RecorderKind, get_agent_settings
from voice_agent.contract import (
    CompletionStatus,
    EndReason,
    EventCreate,
    EventType,
    InterviewComplete,
    LivePlan,
    PlanAgent,
)
from voice_agent.openai_client import create_openai_client
from voice_agent.plan_source import FIXTURE_ID, PlanError, create_plan_source
from voice_agent.recorder import HttpRecorder, LocalRecorder, Recorder
from voice_agent.runner import (
    InterviewRunner,
    LatencyMeter,
    PausableClock,
    create_flow,
    new_id,
    utc_now,
)
from voice_agent.speech_to_text import FluxSTT, TurnListener
from voice_agent.timeline import FILE_PREFIX, Timeline
from voice_agent.turn_call import TurnCaller

logger = logging.getLogger(__name__)

JOIN_TIMEOUT_S = 180.0
# The page needs a moment to read the last status before the room closes
LEAVE_DELAY_S = 2.0
settings = get_agent_settings()


class RoomPublisher:
    """Publishes the current speaker and status as attributes of the agent."""

    def __init__(self, room: rtc.Room) -> None:
        self._room = room

    async def speaker(self, agent: PlanAgent) -> None:
        await self._set(
            {
                "verviq.agent_id": agent.agent_id,
                "verviq.display_name": agent.display_name,
                "verviq.role_type": agent.role_type.value,
            }
        )

    async def ended(self, reason: EndReason) -> None:
        await self._set({"verviq.ended": reason.value})

    async def error(self, message: str) -> None:
        await self._set({"verviq.error": message})

    async def _set(self, attributes: dict[str, str]) -> None:
        try:
            await self._room.local_participant.set_attributes(attributes)
        except Exception:
            # The page is less informative, but the interview can go on
            logger.warning("Room status not published", exc_info=True)


def prewarm(process: JobProcess) -> None:
    process.userdata["vad"] = silero.VAD.load()


server = AgentServer(
    setup_fnc=prewarm,
    ws_url=settings.LIVEKIT_URL or None,
    api_key=settings.LIVEKIT_API_KEY or None,
    api_secret=settings.LIVEKIT_API_SECRET.get_secret_value() or None,
    # Longer than the recorder's flush, so records are not lost on shutdown
    shutdown_process_timeout=20.0,
)


@server.rtc_session(agent_name=settings.LIVEKIT_AGENT_NAME)
async def interview(ctx: JobContext) -> None:
    interview_id = read_interview_id(ctx.job.metadata)
    ctx.log_context_fields = {"interview_id": interview_id}

    await ctx.connect()
    # The console has no room, so nobody joins it
    candidate = "" if ctx.is_fake_job() else await _wait_for_candidate(ctx)
    if candidate is None:
        logger.warning("Nobody joined, so the interview was not started")
        ctx.shutdown("nobody joined")
        return

    http = httpx.AsyncClient(
        base_url=settings.BACKEND_INTERNAL_URL,
        headers={
            "Authorization": f"Bearer {settings.INTERNAL_SERVICE_TOKEN.get_secret_value()}"
        },
    )
    publisher = RoomPublisher(ctx.room)
    try:
        plan = await create_plan_source(settings, interview_id, http).load(interview_id)
    except PlanError as exc:
        logger.error("The interview cannot start: %s", exc)
        recorder = create_recorder(settings, interview_id, interview_id, http)
        await refuse_to_start(recorder, str(exc))
        await http.aclose()
        await publisher.error(
            "This interview could not be started. Please contact the hiring team."
        )
        await asyncio.sleep(LEAVE_DELAY_S)
        ctx.shutdown("plan not usable")
        return

    recorder = create_recorder(settings, interview_id, plan.interview_id, http)
    await _run_interview(ctx, plan, recorder, publisher, http, candidate)


async def _wait_for_candidate(ctx: JobContext) -> str | None:
    try:
        participant = await asyncio.wait_for(ctx.wait_for_participant(), JOIN_TIMEOUT_S)
    except TimeoutError:
        return None
    return participant.identity


async def _run_interview(
    ctx: JobContext,
    plan: LivePlan,
    recorder: Recorder,
    publisher: RoomPublisher,
    http: httpx.AsyncClient,
    candidate: str,
) -> None:
    timeline = create_timeline(plan)
    openai_client = create_openai_client(
        settings.OPEN_AI_KEY.get_secret_value(), timeline
    )
    caller = TurnCaller(
        openai_client,
        model=settings.OPENAI_MODEL_LIVE,
        probe_timeout_ms=settings.PROBE_TIMEOUT_MS,
        timeline=timeline,
    )
    clock = PausableClock()
    runner = InterviewRunner(
        plan=plan,
        flow=create_flow(plan, clock),
        clock=clock,
        caller=caller,
        turn_timeout_s=settings.TURN_TIMEOUT_MS / 1000,
        noise_limit_s=settings.NOISE_LIMIT_S,
        unclear_speech_s=settings.UNCLEAR_SPEECH_S,
        recorder=recorder,
        publisher=publisher,
        rejoin_timeout_s=settings.REJOIN_TIMEOUT_S,
        timeline=timeline,
    )
    task: asyncio.Task[None] | None = None
    ending: asyncio.Task[None] | None = None

    async def cancel_interview() -> None:
        if task is not None:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    async def finish(_reason: str) -> None:
        # Also runs when the process is stopped in the middle of an interview. LiveKit
        # runs shutdown callbacks at the same time, so everything in order is in this one
        if ending is not None:
            ending.cancel()
            await asyncio.gather(ending, return_exceptions=True)
        await cancel_interview()
        await runner.stop(EndReason.ERROR)
        await recorder.aclose()
        await http.aclose()
        await caller.aclose()
        await openai_client.close()
        timeline.close()

    ctx.add_shutdown_callback(finish)

    session = create_session(ctx.proc.userdata["vad"], timeline, runner)
    agents = build_agents(
        plan, settings, on_turn=runner.on_candidate_turn, timeline=timeline
    )
    first = runner.attach(session, agents)
    # All of them, so that neither the greeting nor a handover waits for a connection
    for agent in agents.values():
        agent.warm_up_voice()
    _listen_to_session(session, runner)
    _measure_session(session, timeline)
    closed: asyncio.Future[CloseEvent] = asyncio.get_running_loop().create_future()

    def on_close(event: CloseEvent) -> None:
        if not closed.done():
            closed.set_result(event)

    session.on("close", on_close)
    try:
        await start_session(session, first, ctx.room)
    except Exception:
        logger.exception("The voice session could not start")
        await publisher.error("The call could not be started. Please try again later.")
        await asyncio.sleep(LEAVE_DELAY_S)
        ctx.shutdown("session not started")
        return
    if candidate:
        _follow_candidate(ctx.room, candidate, runner)

    task = asyncio.create_task(runner.run(), name="interview")

    async def leave_at_the_end(interview: asyncio.Task[None]) -> None:
        waiting: set[asyncio.Future[Any]] = {interview, closed}
        await asyncio.wait(waiting, return_when=asyncio.FIRST_COMPLETED)
        if not interview.done():
            reason = closed.result().reason
            timeline.mark("session_closed", reason=reason.value)
            await cancel_interview()
            if reason is CloseReason.JOB_SHUTDOWN:
                # The process is being stopped, so `finish` does the rest
                return
            logger.error("The session closed early", extra={"reason": reason.value})
            try:
                await runner.stop(EndReason.ERROR)
            except Exception:
                # The job must still end. `finish` tries again
                logger.exception("The interview could not be completed")
        await asyncio.sleep(LEAVE_DELAY_S)
        await ctx.delete_room()
        ctx.shutdown("interview ended")

    # Not awaited: LiveKit waits up to 15 seconds for this function when the process is
    # stopped, and closes the session only after that
    ending = asyncio.create_task(leave_at_the_end(task), name="leave")


def create_timeline(plan: LivePlan) -> Timeline:
    name = f"{FILE_PREFIX}{utc_now():%Y%m%d-%H%M%S}-{plan.interview_id[:8]}.jsonl"
    timeline = Timeline(
        Path(settings.RECORDER_DIR) / name, to_log=settings.TIMELINE_TO_LOG
    )
    timeline.mark(
        "settings",
        live_model=settings.OPENAI_MODEL_LIVE,
        turn_timeout_ms=settings.TURN_TIMEOUT_MS,
        eot_threshold=settings.FLUX_EOT_THRESHOLD,
        eager_eot_threshold=settings.FLUX_EAGER_EOT_THRESHOLD,
        eot_timeout_ms=settings.FLUX_EOT_TIMEOUT_MS,
        silence_prompt_s=plan.settings.silence_prompt_s,
    )
    return timeline


def create_session(
    vad: silero.VAD, timeline: Timeline, listener: TurnListener | None = None
) -> AgentSession[None]:
    """Without a language model: the runner makes the only model call itself."""
    eager = settings.FLUX_EAGER_EOT_THRESHOLD
    return AgentSession[None](
        stt=FluxSTT(
            timeline=timeline,
            listener=listener,
            model=settings.FLUX_STT_MODEL,
            eot_threshold=settings.FLUX_EOT_THRESHOLD,
            eot_timeout_ms=settings.FLUX_EOT_TIMEOUT_MS,
            api_key=settings.DEEPGRAM_API_KEY.get_secret_value(),
            eager_eot_threshold=eager or NOT_GIVEN,
        ),
        vad=vad,
        turn_handling={
            "turn_detection": "stt",
            # Flux decides the end of the turn. The default would add 0.5 seconds
            "endpointing": {"min_delay": 0.0},
            "interruption": {
                # The default in development uses LiveKit Inference, which we do not use
                "mode": "vad",
                "min_duration": settings.INTERRUPTION_MIN_DURATION_S,
                "min_words": settings.INTERRUPTION_MIN_WORDS,
                "resume_false_interruption": True,
            },
            # The runner starts its own call early
            "preemptive_generation": {"enabled": False},
        },
        # The runner handles silence
        user_away_timeout=None,
    )


async def start_session(
    session: AgentSession[None], first: InterviewerAgent, room: rtc.Room
) -> None:
    await session.start(
        first,
        room=room,
        room_options=RoomOptions(
            # Typed messages would bypass the interview flow
            text_input=False,
            video_input=False,
            # The runner gives the candidate time to rejoin
            close_on_disconnect=False,
        ),
        # LiveKit's control channel. Anyone in the room could use it to read the
        # interviewers' instructions or to type answers
        session_host=False,
    )


def _listen_to_session(session: AgentSession[None], runner: InterviewRunner) -> None:
    def on_agent_state(event: AgentStateChangedEvent) -> None:
        if event.new_state == "speaking":
            runner.on_agent_speaking()

    def on_words(event: UserInputTranscribedEvent) -> None:
        if event.transcript.strip():
            runner.on_words(event.transcript)

    def on_candidate_state(event: UserStateChangedEvent) -> None:
        runner.on_candidate_sound(event.new_state == "speaking")

    session.on("agent_state_changed", on_agent_state)
    session.on("user_input_transcribed", on_words)
    session.on("user_state_changed", on_candidate_state)


def _measure_session(session: AgentSession[None], timeline: Timeline) -> None:
    def on_agent_state(event: AgentStateChangedEvent) -> None:
        timeline.mark("agent_state", at=event.created_at, state=event.new_state)

    def on_candidate_state(event: UserStateChangedEvent) -> None:
        at = event.speech_timestamp or event.created_at
        timeline.mark("candidate_state", at=at, state=event.new_state)

    session.on("agent_state_changed", on_agent_state)
    session.on("user_state_changed", on_candidate_state)


def _follow_candidate(room: rtc.Room, identity: str, runner: InterviewRunner) -> None:
    """Tell the runner when the candidate leaves and comes back."""

    def check(_participant: rtc.RemoteParticipant | None = None) -> None:
        if identity in room.remote_participants:
            runner.on_candidate_joined()
        else:
            runner.on_candidate_left()

    room.on("participant_disconnected", check)
    room.on("participant_connected", check)

    def on_data(packet: rtc.DataPacket) -> None:
        sender = packet.participant.identity if packet.participant else None
        if sender == identity and is_end_request(packet.data):
            runner.on_end_requested()

    room.on("data_received", on_data)
    # They can already have left while the session was starting
    check()


def is_end_request(data: bytes) -> bool:
    """The only message the page can send. Everything else is ignored."""
    try:
        message = json.loads(data)
    except (ValueError, RecursionError):
        return False
    return isinstance(message, dict) and message.get("type") == "end_interview"


def read_interview_id(metadata: str) -> str:
    """The console has no metadata, so it runs the sample interview."""
    if not metadata:
        return FIXTURE_ID
    return str(json.loads(metadata)["interview_id"])


def create_recorder(
    settings: AgentSettings,
    requested_id: str,
    interview_id: str,
    http: httpx.AsyncClient,
) -> Recorder:
    folder = Path(settings.RECORDER_DIR)
    # The sample interview does not exist in the backend
    if requested_id == FIXTURE_ID or settings.RECORDER is RecorderKind.LOCAL:
        return LocalRecorder(interview_id, folder)
    return HttpRecorder(interview_id, folder, http)


async def refuse_to_start(recorder: Recorder, detail: str) -> None:
    recorder.event(
        EventCreate(
            event_id=new_id(),
            type=EventType.SYSTEM,
            category="interview_not_started",
            detail=detail,
            at=utc_now(),
        )
    )
    recorder.complete(
        InterviewComplete(
            status=CompletionStatus.FAILED,
            end_reason=EndReason.ERROR,
            ended_at=utc_now(),
            latency_summary=LatencyMeter().summary(),
        )
    )
    await recorder.aclose()


if __name__ == "__main__":
    if unusable := settings.unusable_keys():
        raise SystemExit(
            f"Missing in .env, or damaged when copied: {', '.join(unusable)}"
        )
    cli.run_app(server)
