"""The interview agent process. Start it with `python -m voice_agent.main dev`."""

import asyncio
import json
import logging
import sys
from collections.abc import Callable, Sequence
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
from openai import AsyncOpenAI
from pydantic import ValidationError

from livekit import rtc
from voice_agent.agents import InterviewerAgent, build_agents
from voice_agent.call import CallRouter
from voice_agent.config import AgentSettings, RecorderKind, get_agent_settings
from voice_agent.console import stop_audio, use_real_microphone
from voice_agent.contract import (
    ChatPayload,
    ClaimResult,
    LivePlan,
    Place,
    RoleType,
    RoomEvent,
    RoomEventType,
    TypingPayload,
    VisibilityPayload,
)
from voice_agent.discussion.ledger import OpenAINotesModel
from voice_agent.discussion.runner import DiscussionAgent, DiscussionRunner
from voice_agent.discussion.utterance import OpenAITextModel
from voice_agent.discussion.voices import FluxVoices
from voice_agent.errors import describe_error
from voice_agent.ids import new_id, utc_now
from voice_agent.openai_client import create_openai_client
from voice_agent.orchestrator import Orchestrator
from voice_agent.plan_source import (
    FIXTURE_ID,
    FIXTURE_IDS,
    GD_FIXTURE_ID,
    NotOwnerError,
    PlanError,
    PlanSource,
    create_http_client,
    create_plan_source,
)
from voice_agent.recorder import HttpRecorder, LocalRecorder, Recorder
from voice_agent.replay import replay
from voice_agent.room import PageEvents, RoomPublisher, StationEvents
from voice_agent.runner import InterviewRunner, PausableClock
from voice_agent.screen import ScreenReader
from voice_agent.speech_to_text import FluxSTT, TurnListener
from voice_agent.stations import STATION_TIMEOUT_S, StationRoom, StationWatch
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
HAND_OVER_TIMEOUT_S = 10.0
# LiveKit's default, which the interview uses
INTERVIEW_FALSE_INTERRUPTION_S = 2.0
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
    # The plan comes only after the claim, so the backend also names the computers here
    roles = read_stations(ctx.job.metadata)
    candidate: str | None
    if ctx.is_fake_job():
        # The console has no room, so nobody joins it
        candidate = ""
    elif roles:
        stations = StationRoom(ctx.room, interview_id, roles)
        candidate = await stations.wait_for_all(JOIN_TIMEOUT_S)
    else:
        candidate = await _wait_for_candidate(ctx, interview_id)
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
    identity = None if interview_id in FIXTURE_IDS else f"candidate-{interview_id}"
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
    is_in_person = plan.place is Place.IN_PERSON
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
    interview_plan = plan.interview_part()

    def build_interview(
        checkpoint: dict[str, Any] | None, carried: dict[str, Any] | None = None
    ) -> InterviewRunner:
        assert interview_plan is not None
        clock = PausableClock()
        flow, saved = restore_flow(interview_plan, clock, checkpoint, recorder)
        built = InterviewRunner(
            plan=interview_plan,
            flow=flow,
            saved=saved or carried,
            clock=clock,
            caller=caller,
            turn_timeout_s=settings.TURN_TIMEOUT_MS / 1000,
            noise_limit_s=settings.NOISE_LIMIT_S,
            unclear_speech_s=settings.UNCLEAR_SPEECH_S,
            recorder=recorder,
            publisher=publisher,
            rejoin_timeout_s=(
                STATION_TIMEOUT_S if is_in_person else settings.REJOIN_TIMEOUT_S
            ),
            timeline=timeline,
            is_in_person=is_in_person,
        )
        built.screen = ScreenReader(
            openai_client,
            model=settings.SCREEN_READING_MODEL,
            max_reads=settings.SCREEN_READS_MAX,
            on_read=built.on_screen_read,
            on_error=lambda exc: built.on_error(
                exc, "vision", "read_screen", is_recovered=True
            ),
        )
        return built

    voices: FluxVoices | None = None
    discussion: DiscussionRunner | None = None
    if has_discussion_left(plan, claim.checkpoint):
        voices = create_voices(plan, timeline)
        discussion = restore_discussion(
            plan, claim.checkpoint, voices, openai_client, recorder, publisher, timeline
        )
    runner = CallRouter(discussion or build_interview(claim.checkpoint))
    task: asyncio.Task[None] | None = None
    keeping: asyncio.Task[None] | None = None
    ending: asyncio.Task[None] | None = None
    watching: asyncio.Task[None] | None = None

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
        if watching is not None:
            watching.cancel()
        if keeping is not None:
            keeping.cancel()
        runner.abandon()
        await recorder.aclose()
        await http.aclose()
        if runner.screen is not None:
            await runner.screen.aclose()
        if voices is not None:
            await voices.aclose()
        await caller.aclose()
        await openai_client.close()
        timeline.close()

    ctx.add_shutdown_callback(finish)

    session = create_session(
        ctx.proc.userdata["vad"],
        timeline,
        runner,
        keyterms=names_in(plan),
        is_in_person=is_in_person,
    )

    def attach_interview(interview: InterviewRunner) -> InterviewerAgent:
        agents = build_agents(
            interview_plan or plan,
            settings,
            on_turn=interview.on_candidate_turn,
            timeline=timeline,
        )
        # All of them, so that neither the greeting nor a handover waits for a connection
        for agent in agents.values():
            agent.warm_up_voice()
        return interview.attach(session, agents)

    first: InterviewerAgent | DiscussionAgent
    if discussion is not None:
        use_discussion_timing(session)
        first = discussion.attach(session)
        if voices is not None:
            voices.warm_up()
    else:
        assert isinstance(runner.active, InterviewRunner)
        first = attach_interview(runner.active)

    async def run_call() -> None:
        """The group discussion, when there is one, and then the interview."""
        if discussion is not None:
            if not await discussion.run():
                return
            timeline.mark("hand_over")
            interview = build_interview(None, discussion.carry_over())
            interviewer = attach_interview(interview)
            use_interview_timing(session)
            session.update_agent(interviewer)
            async with asyncio.timeout(HAND_OVER_TIMEOUT_S):
                await interviewer.entered.wait()
            runner.go_to_interview(interview)
            await publisher.stage("interview")
        assert isinstance(runner.active, InterviewRunner)
        await runner.active.run()

    _listen_to_session(session, runner)
    _measure_session(session, timeline)
    closed: asyncio.Future[CloseEvent] = asyncio.get_running_loop().create_future()

    def on_close(event: CloseEvent) -> None:
        if not closed.done():
            closed.set_result(event)

    session.on("close", on_close)
    try:
        await start_session(session, first, ctx.room, candidate)
    except Exception as exc:
        runner.on_error(exc, "livekit", "start_session", is_recovered=False)
        # Another agent can try it, once our ownership has run out
        logger.exception("The voice session could not start")
        ctx.shutdown("session not started")
        return

    def is_present() -> bool:
        return not candidate or candidate in ctx.room.remote_participants

    if candidate and is_in_person:
        stations = StationRoom(
            ctx.room, plan.interview_id, [agent.role_type for agent in plan.agents]
        )
        watch = StationWatch(
            ctx.room,
            stations,
            session,
            runner,
            source,
            interview_id=plan.interview_id,
            epoch=claim.epoch,
        )
        # Before the first words, so that nobody talks to a room that is not ready
        watch.check()

        def is_present() -> bool:
            return watch.is_complete

        events = StationEvents(
            plan.interview_id,
            stations.identities.values(),
            lambda: watch.microphone_identity,
        )
        _follow_page(ctx.room, events, runner)
        watching = asyncio.create_task(watch.run(), name="stations")
    elif candidate:
        _follow_candidate(ctx.room, candidate, runner)
        _follow_page(ctx.room, PageEvents(plan.interview_id, candidate), runner)

    task = asyncio.create_task(run_call(), name="interview")
    lost: asyncio.Future[None] = asyncio.get_running_loop().create_future()
    keeping = asyncio.create_task(
        _keep_ownership(source, claim, is_present, runner, publisher, lost),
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
        if not interview.cancelled() and interview.exception() is not None:
            # The interview could not take over from the discussion. The room stays open,
            # and the next agent begins with the interview
            logger.error("The hand-over failed", exc_info=interview.exception())
            ctx.shutdown("hand-over failed")
            return
        await asyncio.sleep(LEAVE_DELAY_S)
        await ctx.delete_room()
        ctx.shutdown("interview ended")

    # Not awaited: LiveKit waits up to 15 seconds for this function when the process is
    # stopped, and closes the session only after that
    ending = asyncio.create_task(leave_at_the_end(task), name="leave")


async def _keep_ownership(
    source: PlanSource,
    claim: ClaimResult,
    is_present: Callable[[], bool],
    runner: CallRouter,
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
                interview_id, claim.epoch, candidate_present=is_present()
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


def has_discussion_left(plan: LivePlan, checkpoint: dict[str, Any] | None) -> bool:
    """After a crash in the interview, the discussion is not held again."""
    return plan.discussion is not None and (
        checkpoint is None or "discussion" in checkpoint
    )


def names_in(plan: LivePlan) -> list[str]:
    """Names that Flux has to recognise, because the candidate calls people by them."""
    round_ = plan.discussion
    if round_ is None:
        return []
    names = [one.display_name for one in round_.participants]
    if round_.moderator is not None:
        names.append(round_.moderator.display_name)
    return names


def create_voices(plan: LivePlan, timeline: Timeline) -> FluxVoices:
    assert plan.discussion is not None
    return FluxVoices(
        plan.discussion,
        api_key=settings.DEEPGRAM_API_KEY.get_secret_value(),
        warm_limit=settings.GD_WARM_VOICES,
        timeline=timeline,
    )


def restore_discussion(
    plan: LivePlan,
    checkpoint: dict[str, Any] | None,
    voices: FluxVoices,
    openai_client: AsyncOpenAI,
    recorder: Recorder,
    publisher: RoomPublisher,
    timeline: Timeline,
) -> DiscussionRunner:
    """The discussion from its last saved state, or from the start."""

    def build(saved: dict[str, Any] | None) -> DiscussionRunner:
        model = settings.OPENAI_MODEL_LIVE
        return DiscussionRunner(
            plan=plan,
            clock=PausableClock(),
            text_model=OpenAITextModel(openai_client, model=model, timeline=timeline),
            notes_model=OpenAINotesModel(openai_client, model=model),
            voices=voices,
            recorder=recorder,
            publisher=publisher,
            utterance_timeout_s=settings.GD_UTTERANCE_TIMEOUT_MS / 1000,
            rejoin_timeout_s=settings.REJOIN_TIMEOUT_S,
            timeline=timeline,
            saved=saved,
        )

    if checkpoint is None:
        return build(None)
    try:
        return build(checkpoint["discussion"])
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        logger.error("Saved state not usable", extra={"error": type(exc).__name__})
        recorder.add(
            describe_error(
                exc, component="agent", operation="restore", is_recovered=False
            )
        )
        return build(None)


def use_discussion_timing(session: AgentSession[None]) -> None:
    """In a discussion, the AI stops for the first word and not only for the second.

    LiveKit reads these values from the session while it runs, so they can be changed
    between the two parts of a call. A test checks that this is still so.
    """
    session.options.interruption.update(
        {
            "min_duration": settings.GD_INTERRUPTION_MIN_DURATION_S,
            "min_words": 0,
            # A paused voice goes on only when the room is quiet, which it may never be
            "resume_false_interruption": False,
            # Otherwise Flux hears silence while an AI comes in on the candidate
            "discard_audio_if_uninterruptible": False,
        }
    )


def use_interview_timing(session: AgentSession[None]) -> None:
    session.options.interruption.update(
        {
            "min_duration": settings.INTERRUPTION_MIN_DURATION_S,
            "min_words": settings.INTERRUPTION_MIN_WORDS,
            "false_interruption_timeout": INTERVIEW_FALSE_INTERRUPTION_S,
            "resume_false_interruption": True,
            "discard_audio_if_uninterruptible": True,
        }
    )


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
    vad: silero.VAD,
    timeline: Timeline,
    listener: TurnListener | None = None,
    *,
    keyterms: Sequence[str] = (),
    is_in_person: bool = False,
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
            keyterm=list(keyterms) or NOT_GIVEN,
        ),
        vad=vad,
        turn_handling={
            "turn_detection": "stt",
            # Flux decides the end of the turn. The default would add 0.5 seconds
            "endpointing": {"min_delay": 0.0},
            "interruption": {
                # In person, the microphone hears our own voice from the other computers.
                # LiveKit then gives silence to Flux while an interviewer speaks
                "enabled": not is_in_person,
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
    session: AgentSession[None],
    first: InterviewerAgent | DiscussionAgent,
    room: rtc.Room,
    candidate: str = "",
) -> None:
    await session.start(
        first,
        room=room,
        room_options=RoomOptions(
            # Typed messages would bypass the interview flow
            text_input=False,
            video_input=False,
            # Otherwise LiveKit listens to whoever joined first
            participant_identity=candidate or NOT_GIVEN,
            # The runner gives the candidate time to rejoin
            close_on_disconnect=False,
        ),
        # LiveKit's control channel. Anyone in the room could use it to read the
        # interviewers' instructions or to type answers
        session_host=False,
    )


def _listen_to_session(session: AgentSession[None], runner: CallRouter) -> None:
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


def _follow_candidate(room: rtc.Room, identity: str, runner: CallRouter) -> None:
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
            runner.on_microphone(False, has_microphone=False)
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
            runner.on_microphone(False, has_microphone=False)

    # The page publishes it a moment after joining
    asyncio.get_running_loop().call_later(MICROPHONE_WAIT_S, check_microphone)


def _follow_page(room: rtc.Room, events: PageEvents, runner: CallRouter) -> None:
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
            case RoomEventType.SPEAKING_MUTED:
                runner.on_speaking_while_muted()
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
        return GD_FIXTURE_ID if settings.GD_FIXTURE else FIXTURE_ID
    return str(json.loads(metadata)["interview_id"])


def read_stations(metadata: str) -> list[RoleType]:
    """The computers to wait for. Empty for an interview that is not in person."""
    if not metadata:
        return []
    return [RoleType(role) for role in json.loads(metadata).get("stations", [])]


def create_recorder(
    settings: AgentSettings,
    requested_id: str,
    claim: ClaimResult,
    http: httpx.AsyncClient,
) -> Recorder:
    folder = Path(settings.RECORDER_DIR)
    interview_id = claim.plan.interview_id
    # The sample interview does not exist in the backend
    if requested_id in FIXTURE_IDS or settings.RECORDER is RecorderKind.LOCAL:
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
