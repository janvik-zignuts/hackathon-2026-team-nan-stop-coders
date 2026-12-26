"""What the voice agent can do. It has no database access, so everything comes here."""

import logging
from datetime import UTC, datetime, timedelta

from pydantic import ValidationError
from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.attempts.models import Attempt
from src.campaigns import service as campaign_service
from src.candidates.models import Application
from src.exceptions import NotFoundError
from src.interview_agent.constants import AgentMessage, RefusedReason
from src.interview_agent.exceptions import ClaimRefusedError
from src.interview_stations import service as station_service
from src.interviews.constants import TurnKind
from src.interviews.models import CandidateQuestion, InterviewTurn
from src.models import AuditedBase
from src.questions.constants import InterviewerRole
from src.questions.models import InterviewQuestion, TestQuestion
from src.recordings import service as recording_service
from src.recordings.constants import RecordingStatus
from src.voice_interviews import service as voice_service
from src.voice_interviews.constants import (
    LEASE_SECONDS,
    RUNNING_STATUSES,
    SessionStatus,
)
from src.voice_interviews.models import (
    ChatMessage,
    InterviewError,
    InterviewEvent,
    TranscriptLine,
    VoiceSession,
)
from voice_agent import contract as live_contract

logger = logging.getLogger(__name__)

_ROLES = {
    live_contract.RoleType.HR: InterviewerRole.HR,
    live_contract.RoleType.CULTURE: InterviewerRole.CULTURE,
    live_contract.RoleType.TECHNICAL: InterviewerRole.TECHNICAL,
    live_contract.RoleType.DOMAIN_EXPERT: InterviewerRole.DOMAIN,
    live_contract.RoleType.MANAGER: InterviewerRole.MANAGER,
}
_INCOMPLETE = frozenset(
    {
        live_contract.EndReason.CANDIDATE_LEFT,
        live_contract.EndReason.CANDIDATE_PAUSED,
        live_contract.EndReason.PAUSE_LIMIT,
    }
)
_NOT_RECORDED = ("off", RecordingStatus.FAILED)
Outcome = tuple[live_contract.RecordStatus, str]
SAVED: Outcome = (live_contract.RecordStatus.SAVED, "")


async def _lock(session: AsyncSession, session_id: str) -> VoiceSession:
    voice = await voice_service.lock_session(session, session_id)
    if voice is None:
        raise NotFoundError
    return voice


async def claim(
    session: AsyncSession, session_id: str, data: live_contract.ClaimRequest
) -> live_contract.ClaimResult:
    """Make one agent process the owner. An owner that is still alive keeps it."""
    voice = await _lock(session, session_id)
    now = datetime.now(UTC)
    if voice.status not in RUNNING_STATUSES:
        raise ClaimRefusedError(AgentMessage.ENDED, "ended")
    is_held = voice.lease_expires_at is not None and voice.lease_expires_at > now
    if is_held and voice.lease_worker != data.worker_id:
        raise ClaimRefusedError(AgentMessage.TAKEN, "taken")
    voice.lease_epoch += 1
    voice.lease_worker = data.worker_id
    voice.lease_expires_at = now + timedelta(seconds=LEASE_SECONDS)
    # Each owner counts its own checkpoints
    voice.checkpoint_sequence = 0
    voice.status = SessionStatus.LIVE
    voice.started_at = voice.started_at or now
    voice.mark_updated(None)
    result = live_contract.ClaimResult(
        epoch=voice.lease_epoch,
        lease_s=LEASE_SECONDS,
        plan=live_contract.LivePlan.model_validate(voice.plan),
        checkpoint=voice.checkpoint,
        recording=await recording_service.read_state(session, voice.id),
    )
    await session.commit()
    return result


async def note_heartbeat(
    session: AsyncSession, session_id: str, data: live_contract.Heartbeat
) -> live_contract.HeartbeatResult:
    voice = await _lock(session, session_id)
    is_owner = voice.status == SessionStatus.LIVE and voice.lease_epoch == data.epoch
    if is_owner:
        now = datetime.now(UTC)
        voice.lease_expires_at = now + timedelta(seconds=LEASE_SECONDS)
        if data.candidate_present:
            voice.candidate_seen_at = now
            await session.execute(
                update(Attempt)
                .where(Attempt.id == voice.attempt_id)
                .values(last_seen_at=now, updated_by=None)
                .execution_options(synchronize_session=False)
            )
    recording = await recording_service.read_state(session, voice.id)
    await session.commit()
    if is_owner and recording in _NOT_RECORDED:
        # The agent asked for it before its first heartbeat. A recording that breaks off
        # later does not stop the interview
        await voice_service.stop_unrecorded(session, session_id)
        is_owner = await _is_still_owner(session, session_id, data.epoch)
    return live_contract.HeartbeatResult(is_owner=is_owner, recording=recording)


async def move_microphone(
    session: AsyncSession, session_id: str, data: live_contract.MicrophoneRequest
) -> live_contract.MicrophoneResult:
    """In person: which computer listens to the candidate from now on."""
    return await station_service.move_microphone(session, session_id, data)


async def start_recording(session: AsyncSession, session_id: str) -> str:
    """The agent calls this when the candidate is in the room."""
    voice = await voice_service.lock_session(session, session_id)
    if voice is None:
        raise NotFoundError
    state = await recording_service.start(session, voice)
    if state in _NOT_RECORDED:
        await voice_service.stop_unrecorded(session, session_id)
    return state


async def _is_still_owner(session: AsyncSession, session_id: str, epoch: int) -> bool:
    """Read again, because the interview can have been stopped a moment ago."""
    row = (
        await session.execute(
            select(VoiceSession.status, VoiceSession.lease_epoch).where(
                VoiceSession.id == session_id
            )
        )
    ).one()
    return bool(row.status == SessionStatus.LIVE and row.lease_epoch == epoch)


# Records


async def save_records(
    session: AsyncSession, session_id: str, data: live_contract.RecordBatch
) -> list[live_contract.RecordOutcome]:
    """Save records in their order. One that fails does not stop the others.

    Facts of an earlier owner are still true, so they are saved. Only the current owner
    may change the state of the interview.
    """
    voice = await _lock(session, session_id)
    application = await session.get(Application, voice.application_id)
    if application is None or application.withdrawn_at is not None:
        # Words of a person whose data was deleted must not come back
        await session.commit()
        return [
            live_contract.RecordOutcome(
                record_id=record.record_id,
                status=live_contract.RecordStatus.REFUSED,
                reason=RefusedReason.REMOVED,
            )
            for record in data.records
        ]
    outcomes = []
    for record in data.records:
        try:
            async with session.begin_nested():
                status, reason = await _save(
                    session, voice, application, data.epoch, record
                )
                await session.flush()
        except (IntegrityError, ValidationError) as exc:
            logger.error("Record %s refused: %s", record.kind, type(exc).__name__)
            status = live_contract.RecordStatus.REFUSED
            reason = RefusedReason.NOT_VALID
        except DBAPIError as exc:
            if exc.connection_invalidated:
                raise
            logger.error("Record %s failed: %s", record.kind, type(exc).__name__)
            status, reason = live_contract.RecordStatus.RETRY, "database"
        outcomes.append(
            live_contract.RecordOutcome(
                record_id=record.record_id, status=status, reason=reason
            )
        )
    await session.commit()
    return outcomes


async def _save(
    session: AsyncSession,
    voice: VoiceSession,
    application: Application,
    epoch: int,
    record: live_contract.AnyRecord,
) -> Outcome:
    match record:
        case live_contract.QuestionRecord():
            return await _save_question(session, voice, application, record)
        case live_contract.AnswerRecord():
            return await _save_answer(session, voice, record)
        case live_contract.TurnRecord():
            await _insert(
                session,
                TranscriptLine,
                id=record.record_id,
                session_id=voice.id,
                seq=record.seq,
                speaker=record.speaker,
                agent_name=_name(voice, record.agent_id),
                speaker_id=record.agent_id,
                turn_id=await _known_turn(session, voice, record.question_id),
                body=record.text,
                was_interrupted=record.interrupted,
                interrupted_by=record.interrupted_by,
                started_at=record.started_at,
                ended_at=record.ended_at,
                round_id=record.round_id,
                phase=record.phase,
                is_fixed_line=record.is_fixed_line,
                longest_pause_ms=record.longest_pause_ms,
                long_pauses=record.long_pauses,
            )
        case live_contract.ChatRecord():
            await _insert(
                session,
                ChatMessage,
                id=record.record_id,
                session_id=voice.id,
                sender=record.sender,
                agent_name=_name(voice, record.agent_id),
                turn_id=await _known_turn(session, voice, record.question_id),
                body=record.text,
                is_code=record.is_code,
                sent_at=record.at,
            )
        case live_contract.EventRecord():
            await _insert(
                session,
                InterviewEvent,
                id=record.record_id,
                session_id=voice.id,
                type=record.type,
                category=record.category,
                detail=record.detail,
                turn_id=await _known_turn(session, voice, record.question_id),
                happened_at=record.at,
            )
        case live_contract.ErrorRecord():
            details = {
                "session_id": voice.id,
                "epoch": str(epoch),
                "agent_id": record.agent_id,
                "question_id": record.question_id,
            }
            await _insert(
                session,
                InterviewError,
                id=record.record_id,
                session_id=voice.id,
                component=record.component,
                operation=record.operation,
                error_type=record.error_type,
                message=record.message,
                stack=record.stack,
                details={key: value for key, value in details.items() if value},
                retries=record.retries,
                is_recovered=record.is_recovered,
                happened_at=record.at,
            )
        case live_contract.CheckpointRecord():
            if epoch != voice.lease_epoch or voice.status != SessionStatus.LIVE:
                return live_contract.RecordStatus.STALE, ""
            # An older one that comes late changes nothing
            if record.sequence > voice.checkpoint_sequence:
                voice.checkpoint = record.state
                voice.checkpoint_sequence = record.sequence
                voice.checkpoint_at = record.at
                voice.mark_updated(None)
        case live_contract.DiscussionSummaryRecord():
            voice.discussion_summary = record.model_dump(
                mode="json", exclude={"kind", "record_id", "at", "round_id"}
            )
            voice.mark_updated(None)
        case live_contract.DiscussionLedgerRecord():
            voice.discussion_ledger = record.model_dump(
                mode="json", exclude={"kind", "record_id", "at", "round_id"}
            )
            voice.mark_updated(None)
        case live_contract.CompleteRecord():
            return await _complete(session, voice, epoch, record)
    return SAVED


async def _insert(
    session: AsyncSession, model: type[AuditedBase], **values: object
) -> None:
    """The agent makes every ID, so the same record twice changes nothing."""
    await session.execute(
        insert(model).values(**values).on_conflict_do_nothing(index_elements=["id"])
    )


def _name(voice: VoiceSession, agent_id: str | None) -> str:
    for agent in voice.plan["agents"]:
        if agent["agent_id"] == agent_id:
            return agent["display_name"]
    return live_contract.names_in_discussion(voice.plan).get(agent_id or "", "")


async def _known_turn(
    session: AsyncSession, voice: VoiceSession, question_id: str | None
) -> str | None:
    """The question of this interview, or None: its words matter more than the link."""
    if question_id is None:
        return None
    return await session.scalar(
        select(InterviewTurn.id).where(
            InterviewTurn.id == question_id,
            InterviewTurn.attempt_id == voice.attempt_id,
        )
    )


async def _save_question(
    session: AsyncSession,
    voice: VoiceSession,
    application: Application,
    record: live_contract.QuestionRecord,
) -> Outcome:
    if await session.get(InterviewTurn, record.record_id) is not None:
        return SAVED
    agent = next(
        (a for a in voice.plan["agents"] if a["agent_id"] == record.agent_id), None
    )
    if agent is None:
        return live_contract.RecordStatus.REFUSED, RefusedReason.NOT_IN_PLAN
    root = None
    if record.parent_question_id is not None:
        parent = await session.scalar(
            select(InterviewTurn).where(
                InterviewTurn.id == record.parent_question_id,
                InterviewTurn.attempt_id == voice.attempt_id,
            )
        )
        if parent is None:
            return (
                live_contract.RecordStatus.RETRY,
                RefusedReason.QUESTION_MISSING,
            )
        # Marks belong to the main question, so a chain of follow-ups points to it
        root = parent
        if parent.parent_id is not None:
            root = await session.get(InterviewTurn, parent.parent_id) or parent

    question_id = test_question_id = candidate_question_id = skill_id = None
    if record.plan_item_id is not None and root is None:
        # A planned question keeps its ID from the bank, when it came from there
        for model in (InterviewQuestion, TestQuestion):
            found = await session.scalar(
                select(model).where(
                    model.id == record.plan_item_id,
                    model.campaign_job_id == application.campaign_job_id,
                )
            )
            if found is None:
                continue
            # The bank knows the skill, even when the plan had no room for it
            skill_id = found.skill_id
            if model is InterviewQuestion:
                question_id = found.id
            else:
                test_question_id = found.id
            break
        else:
            about_resume = await session.scalar(
                select(CandidateQuestion).where(
                    CandidateQuestion.id == record.plan_item_id,
                    CandidateQuestion.application_id == application.id,
                )
            )
            if about_resume is not None:
                skill_id = about_resume.skill_id
                candidate_question_id = about_resume.id
    kind = TurnKind.QUESTION
    if root is not None:
        kind = TurnKind.FOLLOW_UP
        question_id, test_question_id = root.question_id, root.test_question_id
        candidate_question_id = root.candidate_question_id
    elif test_question_id is not None:
        kind = TurnKind.OWN_ANSWER

    # After a crash, the next owner can count from an older position
    last = await session.scalar(
        select(func.max(InterviewTurn.position)).where(
            InterviewTurn.attempt_id == voice.attempt_id
        )
    )
    turn = InterviewTurn(
        id=record.record_id,
        attempt_id=voice.attempt_id,
        position=0 if last is None else max(last + 1, record.position),
        question_id=question_id,
        test_question_id=test_question_id,
        candidate_question_id=candidate_question_id,
        asked_by=_ROLES[live_contract.RoleType(agent["role_type"])],
        kind=kind,
        parent_id=root.id if root else None,
        skill_id=skill_id
        or await _find_skill(session, application, record.skill, root),
        skill_name=(record.skill or (root.skill_name if root else ""))[:200],
        origin=record.origin,
        agent_id=record.agent_id,
        context_ref=record.context_ref,
        status="asked",
        body=record.text,
        answer="",
        asked_at=record.at,
    )
    turn.mark_created(None)
    session.add(turn)
    return SAVED


async def _find_skill(
    session: AsyncSession,
    application: Application,
    name: str | None,
    root: InterviewTurn | None,
) -> str | None:
    """Campaign marks and reports need a skill of the campaign for each question."""
    if application.campaign_job_id is None:
        return None
    skills = await campaign_service.list_job_skills(
        session, application.campaign_job_id
    )
    wanted = (name or "").strip().lower()
    for skill in skills:
        if skill.name.lower() == wanted:
            return skill.id
    if root is not None:
        return root.skill_id
    return skills[0].id if skills else None


async def _save_answer(
    session: AsyncSession, voice: VoiceSession, record: live_contract.AnswerRecord
) -> Outcome:
    turn = await session.scalar(
        select(InterviewTurn)
        .where(
            InterviewTurn.id == record.question_id,
            InterviewTurn.attempt_id == voice.attempt_id,
            InterviewTurn.deleted_at.is_(None),
        )
        .with_for_update()
    )
    if turn is None:
        return live_contract.RecordStatus.RETRY, RefusedReason.QUESTION_MISSING
    # A longer version of the same answer replaces the first one, never the other way
    if turn.answered_at is None or record.at >= turn.answered_at or not turn.answer:
        turn.answer = record.text
        turn.answered_at = record.at
        turn.status = record.status
        turn.mark_updated(None)
    return SAVED


async def _complete(
    session: AsyncSession,
    voice: VoiceSession,
    epoch: int,
    record: live_contract.CompleteRecord,
) -> Outcome:
    if epoch != voice.lease_epoch:
        return live_contract.RecordStatus.STALE, ""
    if voice.status not in RUNNING_STATUSES:
        return SAVED
    voice.latency = record.latency_summary.model_dump(mode="json")
    status = SessionStatus.FINISHED
    if record.end_reason is live_contract.EndReason.NO_SHOW:
        status = SessionStatus.NO_SHOW
    elif (
        record.status is live_contract.CompletionStatus.FAILED
        or record.end_reason in _INCOMPLETE
    ):
        # A person decides what happens next. `end_reason` says what it was
        status = SessionStatus.FAILED
    await voice_service.end_session(
        session, voice, status=status, end_reason=record.end_reason
    )
    return SAVED
