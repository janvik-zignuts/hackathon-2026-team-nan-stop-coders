"""The interview agent process. Start it with `python -m voice_agent.main dev`."""

import asyncio
import json
import logging
import sys
from pathlib import Path
from typing import Any

import httpx
from livekit.agents import (
    NOT_GIVEN,
    AgentServer,
    AgentSession,
    AgentStateChangedEvent,
    AutoSubscribe,
    CloseEvent,
    CloseReason,
    ErrorEvent,
    JobContext,
    JobProcess,
    UserInputTranscribedEvent,
    UserStateChangedEvent,
    cli,
)
from livekit.agents.voice.room_io import RoomOptions
from livekit.plugins import silero
from pydantic import ValidationError

from livekit import rtc
from voice_agent.agents import InterviewerAgent, build_agents
from voice_agent.config import AgentSettings, RecorderKind, get_agent_settings
from voice_agent.console import stop_audio, use_real_microphone
from voice_agent.contract import (
    ChatPayload,
    ClaimResult,
    LivePlan,
    RoomEvent,
    RoomEventType,
    TypingPayload,
    VisibilityPayload,
)
from voice_agent.errors import describe_error
from voice_agent.ids import new_id, utc_now
from voice_agent.openai_client import create_openai_client
from voice_agent.orchestrator import Orchestrator
from voice_agent.plan_source import (
    FIXTURE_ID,
    NotOwnerError,
    PlanError,
    PlanSource,
    create_http_client,
    create_plan_source,
)
from voice_agent.recorder import HttpRecorder, LocalRecorder, Recorder
from voice_agent.replay import replay
from voice_agent.room import PageEvents, RoomPublisher
from voice_agent.runner import InterviewRunner, PausableClock
from voice_agent.screen import ScreenReader
from voice_agent.speech_to_text import FluxSTT, TurnListener
from voice_agent.timeline import FILE_PREFIX, Timeline
from voice_agent.turn_call import TurnCaller

logger = logging.getLogger(__name__)

JOIN_TIMEOUT_S = 180.0
# The page needs a moment to read the last status before the room closes
LEAVE_DELAY_S = 2.0
# Three can be missed before the lease ends
HEARTBEATS_PER_LEASE = 3
# Someone who looks at another window for a moment has not left
HIDDEN_LIMIT_S = 5.0
REPLAY_LIMIT_S = 20.0
MICROPHONE_WAIT_S = 8.0
NOT_STARTED = "This interview could not be started. Please contact the hiring team."
settings = get_agent_settings()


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

    # Audio only: a camera is for the recording, and a shared screen is asked for later
    await ctx.connect(auto_subscribe=AutoSubscribe.AUDIO_ONLY)
    # The console has no room, so nobody joins it
    candidate = (
        "" if ctx.is_fake_job() else await _wait_for_candidate(ctx, interview_id)
    )
    if candidate is None:
        # Nothing was claimed. The backend notes the no-show when the time is over
        logger.warning("Nobody joined, so the interview was not started")
        ctx.shutdown("nobody joined")
        return

    http = create_http_client(settings)
    source = create_plan_source(settings, interview_id, http)
    publisher = RoomPublisher(ctx.room, interview_id)
    try:
        claim = await source.claim(interview_id, f"{ctx.worker_id}:{ctx.job.id}"[:100])
    except NotOwnerError:
        logger.warning("Another agent runs this interview, or it has ended")
        await http.aclose()
        ctx.shutdown("not the owner")
        return
    except PlanError as exc:
        # Not completed: nobody owns it, and the backend closes it after a while
        logger.error("The interview cannot start: %s", exc)
        await http.aclose()
        await publisher.error(NOT_STARTED)
        await asyncio.sleep(LEAVE_DELAY_S)
        ctx.shutdown("plan not usable")
        return

    recorder = create_recorder(settings, interview_id, claim, http)
    leftovers = None
    if settings.RECORDER is RecorderKind.HTTP:
        # Also after a crash of another interview, without waiting for a restart
        leftovers = asyncio.create_task(_send_leftovers((interview_id, claim.epoch)))
    await _run_interview(ctx, claim, source, recorder, publisher, http, candidate)
    if leftovers is not None:
        await leftovers


async def _wait_for_candidate(ctx: JobContext, interview_id: str) -> str | None:
    identity = None if interview_id == FIXTURE_ID else f"candidate-{interview_id}"
    try:
        participant = await asyncio.wait_for(
            ctx.wait_for_participant(identity=identity), JOIN_TIMEOUT_S
        )
    except TimeoutError:
        return None
    return participant.identity


async def _run_interview(
    ctx: JobContext,
    claim: ClaimResult,
    source: PlanSource,
    recorder: Recorder,
    publisher: RoomPublisher,
    http: httpx.AsyncClient,
    candidate: str,
) -> None:
    plan = claim.plan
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
    flow, saved = restore_flow(plan, clock, claim.checkpoint, recorder)
    runner = InterviewRunner(
        plan=plan,
        flow=flow,
        saved=saved,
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
    runner.screen = ScreenReader(
        openai_client,
        model=settings.SCREEN_READING_MODEL,
        max_reads=settings.SCREEN_READS_MAX,
        on_read=runner.on_screen_read,
        on_error=lambda exc: runner.on_error(
            exc, "vision", "read_screen", is_recovered=True
        ),
    )
    task: asyncio.Task[None] | None = None
    keeping: asyncio.Task[None] | None = None
    ending: asyncio.Task[None] | None = None

    async def cancel_interview() -> None:
        if task is not None:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    async def finish(_reason: str) -> None:
        # Also runs when the process is stopped in the middle of an interview. Then the
        # interview stays open, and the backend sends another agent that goes on from the
        # last checkpoint. LiveKit runs shutdown callbacks at the same time, so
        # everything in order is in this one
        if ending is not None:
            ending.cancel()
            await asyncio.gather(ending, return_exceptions=True)
        if ctx.is_fake_job():
            await asyncio.to_thread(stop_audio)
        await cancel_interview()
        if keeping is not None:
            keeping.cancel()
        runner.abandon()
        await recorder.aclose()
        await http.aclose()
        if runner.screen is not None:
            await runner.screen.aclose()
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
    except Exception as exc:
        runner.on_error(exc, "livekit", "start_session", is_recovered=False)
        # Another agent can try it, once our ownership has run out
        logger.exception("The voice session could not start")
        ctx.shutdown("session not started")
        return
    if candidate:
        _follow_candidate(ctx.room, candidate, runner)
        _follow_page(ctx.room, PageEvents(plan.interview_id, candidate), runner)

    task = asyncio.create_task(runner.run(), name="interview")
    lost: asyncio.Future[None] = asyncio.get_running_loop().create_future()
    keeping = asyncio.create_task(
        _keep_ownership(ctx, source, claim, candidate, runner, publisher, lost),
        name="ownership",
    )

    async def leave_at_the_end(interview: asyncio.Task[None]) -> None:
        waiting: set[asyncio.Future[Any]] = {interview, closed, lost}
        await asyncio.wait(waiting, return_when=asyncio.FIRST_COMPLETED)
        if not interview.done() and lost.done():
            # Another agent talks to the candidate now, in this same room
            await cancel_interview()
            runner.abandon()
            ctx.shutdown("another agent took over")
            return
        if not interview.done():
            reason = closed.result().reason
            timeline.mark("session_closed", reason=reason.value)
            await cancel_interview()
            if reason is CloseReason.JOB_SHUTDOWN:
                # The process is being stopped, so `finish` does the rest
                return
            logger.error("The session closed early", extra={"reason": reason.value})
            # The room stays open, so that the next agent can go on in it
            ctx.shutdown("session closed early")
            return
        await asyncio.sleep(LEAVE_DELAY_S)
        await ctx.delete_room()
        ctx.shutdown("interview ended")

    # Not awaited: LiveKit waits up to 15 seconds for this function when the process is
    # stopped, and closes the session only after that
    ending = asyncio.create_task(leave_at_the_end(task), name="leave")


async def _keep_ownership(
    ctx: JobContext,
    source: PlanSource,
    claim: ClaimResult,
    candidate: str,
    runner: InterviewRunner,
    publisher: RoomPublisher,
    lost: asyncio.Future[None],
) -> None:
    """Renew the ownership, start the recording and tell the page about both."""
    interview_id = claim.plan.interview_id

    async def show(state: str | None) -> None:
        if state is not None and runner.on_recording(state):
            await publisher.recording(state)

    try:
        await show(await source.start_recording(interview_id))
    except Exception as exc:
        # The interview goes on. The hiring team sees that there is no recording
        logger.warning("Recording not started", extra={"error": type(exc).__name__})
        runner.on_error(exc, "recording", "start", is_recovered=True)
    while not runner.is_completed:
        await asyncio.sleep(claim.lease_s / HEARTBEATS_PER_LEASE)
        try:
            result = await source.heartbeat(
                interview_id,
                claim.epoch,
                candidate_present=not candidate
                or candidate in ctx.room.remote_participants,
            )
        except Exception as exc:
            logger.warning("Heartbeat failed", extra={"error": type(exc).__name__})
            continue
        if result is None:
            # Without the backend nobody else can take over, so we go on
            continue
        await show(result.recording)
        if not result.is_owner and not runner.is_completed:
            logger.error("Another agent owns the interview, or it was ended")
            lost.set_result(None)
            return


def restore_flow(
    plan: LivePlan,
    clock: PausableClock,
    checkpoint: dict[str, Any] | None,
    recorder: Recorder,
) -> tuple[Orchestrator, dict[str, Any] | None]:
    """The interview from its last saved state, or from the start."""
    flow = Orchestrator(plan, clock=clock, new_id=new_id)
    if checkpoint is None:
        return flow, None
    try:
        flow.restore(checkpoint["flow"])
        saved = checkpoint["runner"]
        return flow, {
            "seq": int(saved["seq"]),
            "pause_used_s": float(saved["pause_used_s"]),
            "last_asked_id": saved["last_asked_id"],
            "history": [(str(who), str(text)) for who, text in saved["history"]],
        }
    except (KeyError, TypeError, ValueError) as exc:
        logger.error("Saved state not usable", extra={"error": type(exc).__name__})
        recorder.add(
            describe_error(
                exc, component="agent", operation="restore", is_recovered=False
            )
        )
        return Orchestrator(plan, clock=clock, new_id=new_id), None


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
        silence_steps_s=plan.settings.silence.as_tuple(),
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

    def on_error(event: ErrorEvent) -> None:
        # LiveKit tries again by itself while the error is recoverable
        kind = type(event.error).__name__
        cause = getattr(event.error, "error", None)
        if isinstance(cause, BaseException):
            can_go_on = bool(getattr(event.error, "recoverable", False))
            runner.on_error(cause, kind, "speech", is_recovered=can_go_on)

    session.on("error", on_error)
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

    def on_track(
        publication: rtc.RemoteTrackPublication, participant: rtc.RemoteParticipant
    ) -> None:
        if participant.identity != identity:
            return
        if publication.source == rtc.TrackSource.SOURCE_MICROPHONE:
            runner.on_microphone(not publication.muted)
        elif publication.source == rtc.TrackSource.SOURCE_SCREENSHARE:
            runner.on_sharing(True)
            if runner.screen is not None and runner.screen.is_available:
                publication.set_subscribed(True)

    def on_track_gone(
        publication: rtc.RemoteTrackPublication, participant: rtc.RemoteParticipant
    ) -> None:
        if participant.identity != identity:
            return
        if publication.source == rtc.TrackSource.SOURCE_MICROPHONE:
            runner.on_microphone(False)
        elif publication.source == rtc.TrackSource.SOURCE_SCREENSHARE:
            runner.on_sharing(False)
            if runner.screen is not None:
                runner.screen.stop_following()

    def on_subscribed(
        track: rtc.Track,
        publication: rtc.RemoteTrackPublication,
        participant: rtc.RemoteParticipant,
    ) -> None:
        if (
            participant.identity == identity
            and publication.source == rtc.TrackSource.SOURCE_SCREENSHARE
            and runner.screen is not None
        ):
            runner.screen.follow(track)

    def on_mute(
        participant: rtc.Participant, publication: rtc.TrackPublication
    ) -> None:
        if (
            participant.identity == identity
            and publication.source == rtc.TrackSource.SOURCE_MICROPHONE
        ):
            runner.on_microphone(not publication.muted)

    room.on("track_published", on_track)
    room.on("track_unpublished", on_track_gone)
    room.on("track_subscribed", on_subscribed)
    room.on("track_muted", on_mute)
    room.on("track_unmuted", on_mute)
    # They can already have left while the session was starting
    check()
    participant = room.remote_participants.get(identity)
    if participant is not None:
        for publication in participant.track_publications.values():
            on_track(publication, participant)
            if publication.track is not None:
                on_subscribed(publication.track, publication, participant)

    def check_microphone() -> None:
        """Without a microphone track, they are not silent but muted."""
        present = room.remote_participants.get(identity)
        if present is not None and not any(
            publication.source == rtc.TrackSource.SOURCE_MICROPHONE
            for publication in present.track_publications.values()
        ):
            runner.on_microphone(False)

    # The page publishes it a moment after joining
    asyncio.get_running_loop().call_later(MICROPHONE_WAIT_S, check_microphone)


def _follow_page(room: rtc.Room, events: PageEvents, runner: InterviewRunner) -> None:
    """Pass on what the candidate does on the page. Nothing in it is a fact by itself."""
    hiding: asyncio.TimerHandle | None = None

    def on_hidden() -> None:
        # Again, because sharing often starts after the page is already hidden
        if not runner.is_sharing:
            runner.on_pause("left_page")

    def on_visible(is_visible: bool) -> None:
        nonlocal hiding
        if hiding is not None:
            hiding.cancel()
            hiding = None
        # Whoever shares a screen has to look at other windows
        if not is_visible and not runner.is_sharing:
            loop = asyncio.get_running_loop()
            hiding = loop.call_later(HIDDEN_LIMIT_S, on_hidden)

    def handle(event: RoomEvent) -> None:
        match event.type:
            case RoomEventType.READY:
                runner.on_ready()
            case RoomEventType.CHAT:
                runner.on_chat(event.id, ChatPayload.model_validate(event.payload))
            case RoomEventType.TYPING:
                payload = TypingPayload.model_validate(event.payload)
                runner.on_typing(payload.is_typing)
            case RoomEventType.VISIBILITY:
                seen = VisibilityPayload.model_validate(event.payload)
                on_visible(seen.is_visible)
            case RoomEventType.PAUSE:
                runner.on_pause("asked")
            case RoomEventType.RESUME:
                runner.on_resume()
            case RoomEventType.END:
                runner.on_end_requested()

    def on_data(packet: rtc.DataPacket) -> None:
        event = events.read(packet)
        if event is None:
            return
        try:
            handle(event)
        except ValidationError:
            logger.warning("Page event not valid", extra={"type": event.type.value})

    room.on("data_received", on_data)


def read_interview_id(metadata: str) -> str:
    """The console has no metadata, so it runs the sample interview."""
    if not metadata:
        return FIXTURE_ID
    return str(json.loads(metadata)["interview_id"])


def create_recorder(
    settings: AgentSettings,
    requested_id: str,
    claim: ClaimResult,
    http: httpx.AsyncClient,
) -> Recorder:
    folder = Path(settings.RECORDER_DIR)
    interview_id = claim.plan.interview_id
    # The sample interview does not exist in the backend
    if requested_id == FIXTURE_ID or settings.RECORDER is RecorderKind.LOCAL:
        return LocalRecorder(interview_id, folder)
    return HttpRecorder(interview_id, folder, http, epoch=claim.epoch)


async def _send_leftovers(owned: tuple[str, int] | None = None) -> None:
    """Records of earlier interviews that did not reach the backend."""
    try:
        async with asyncio.timeout(REPLAY_LIMIT_S):
            count = await replay(owned)
    except Exception as exc:
        # They stay on the disk, and the next start tries again
        logger.warning("Journals not sent", extra={"error": type(exc).__name__})
    else:
        if count:
            logger.info("Journals sent", extra={"count": count})


if __name__ == "__main__":
    if unusable := settings.unusable_keys():
        raise SystemExit(
            f"Missing in .env, or damaged when copied: {', '.join(unusable)}"
        )
    if settings.RECORDER is RecorderKind.HTTP:
        asyncio.run(_send_leftovers())
    use_real_microphone(sys.argv[1:])
    cli.run_app(server)
