from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.audit.service import record_event
from src.auth.models import AppUser
from src.auth.service import AuthContext
from src.background_jobs.constants import JobStatus
from src.background_jobs.models import BackgroundJob
from src.background_jobs.service import add_job
from src.campaigns.constants import FULL_SHARE
from src.candidates import service as candidate_service
from src.exceptions import NotFoundError
from src.gd_evaluations import utils
from src.gd_evaluations.config import scoring_settings
from src.gd_evaluations.constants import (
    DEFAULT_ROUND_WEIGHT,
    EVALUATE_JOB,
    EVALUATION_SUBJECT,
    PROMPT_VERSION,
    SCORING_CONSENT_VERSION,
    AuditAction,
    Band,
    Competency,
    Confidence,
    Coverage,
    DiscussionScoreMessage,
    EvaluationStatus,
    Flag,
    Metric,
    ScoringState,
    Unit,
)
from src.gd_evaluations.exceptions import DiscussionScoreConflictError
from src.gd_evaluations.models import (
    CompetencyScore,
    DiscussionEvaluation,
    DiscussionMetric,
    DiscussionRubric,
)
from src.gd_evaluations.schemas import (
    CheckedPass,
    CompetencyRead,
    CountingUpdate,
    DiscussionScoreRead,
    EvidenceRead,
    MomentRead,
    NotableMoment,
    OverrideRead,
    OverrideUpdate,
    QuotedLine,
    RoundPart,
    RubricCompetency,
    RubricLevels,
    RubricRead,
    ScoreRead,
    ScoringStarted,
    SignalRead,
    SpeakingShare,
    VersionRead,
)
from src.gd_evaluations.utils import CANDIDATE, Discussion, Event, Line
from src.group_discussions.schemas import DiscussionSetup
from src.models import generate_id
from src.recordings import service as recording_service
from src.recordings import utils as recording_utils
from src.recordings.models import InterviewRecording
from src.reports import service as report_service
from src.voice_interviews.constants import RUNNING_STATUSES
from src.voice_interviews.models import (
    ChatMessage,
    InterviewEvent,
    InterviewInvitation,
    TranscriptLine,
    VoiceSession,
)
from voice_agent import contract as live_contract

DISCUSSION_PHASES = (
    live_contract.TranscriptPhase.GD_OPENING,
    live_contract.TranscriptPhase.GD_DISCUSSION,
    live_contract.TranscriptPhase.GD_CONCLUSION,
)
ABUSIVE = live_contract.Category.ABUSIVE.value


# The rubric


async def _get_rubric(session: AsyncSession) -> DiscussionRubric:
    rubric = await session.scalar(
        select(DiscussionRubric)
        .where(DiscussionRubric.deleted_at.is_(None))
        .order_by(DiscussionRubric.version.desc())
        .limit(1)
    )
    if rubric is None:
        raise NotFoundError
    return rubric


async def read_rubric(session: AsyncSession) -> RubricRead:
    rubric = await _get_rubric(session)
    return RubricRead(
        version=rubric.version,
        competencies=[
            RubricCompetency(
                code=one["code"],
                name=one["name"],
                description=one["description"],
                weight=one["weight"],
                levels=RubricLevels(
                    low=one["anchors"]["1"],
                    middle=one["anchors"]["3"],
                    high=one["anchors"]["5"],
                ),
            )
            for one in rubric.competencies
        ],
        not_scored=rubric.not_scored,
    )


# What happened in the discussion


def find_round(voice: VoiceSession) -> dict[str, Any] | None:
    return next(
        (
            round_
            for round_ in voice.plan.get("rounds", [])
            if round_["type"] == live_contract.RoundType.GROUP_DISCUSSION
        ),
        None,
    )


def is_own_round(voice: VoiceSession) -> bool:
    """Whether the call was nothing but a group discussion."""
    return all(
        round_["type"] == live_contract.RoundType.GROUP_DISCUSSION
        for round_ in voice.plan.get("rounds", [])
    )


async def _was_held(
    session: AsyncSession, voice: VoiceSession, *, after: datetime | None = None
) -> bool:
    """Whether anybody spoke in the discussion, or whether it went on after a time."""
    if find_round(voice) is None:
        return False
    is_later = [TranscriptLine.created_at > after] if after is not None else []
    return bool(
        await session.scalar(
            select(
                exists().where(
                    TranscriptLine.session_id == voice.id,
                    TranscriptLine.phase.in_(DISCUSSION_PHASES),
                    TranscriptLine.deleted_at.is_(None),
                    *is_later,
                )
            )
        )
    )


async def _has_consent(session: AsyncSession, voice: VoiceSession) -> bool:
    """Whoever agreed to an older notice was promised that nobody scores it."""
    version = await session.scalar(
        select(InterviewInvitation.consent_version).where(
            InterviewInvitation.id == voice.invitation_id
        )
    )
    return version is not None and version >= SCORING_CONSENT_VERSION


async def load_discussion(session: AsyncSession, voice: VoiceSession) -> Discussion:
    """The lines, typed messages and events of the discussion, in their order."""
    round_ = find_round(voice)
    if round_ is None:
        raise NotFoundError
    moderator_id = (round_["moderator"] or {}).get("participant_id")
    names = {
        CANDIDATE: (voice.plan.get("candidate") or {}).get("first_name", ""),
        **live_contract.names_in_discussion(voice.plan),
    }
    rows = (
        await session.scalars(
            select(TranscriptLine)
            .where(
                TranscriptLine.session_id == voice.id,
                TranscriptLine.phase.in_(DISCUSSION_PHASES),
                TranscriptLine.deleted_at.is_(None),
            )
            .order_by(TranscriptLine.started_at, TranscriptLine.seq)
        )
    ).all()
    lines = [
        Line(
            id=row.id,
            speaker_id=row.speaker_id or CANDIDATE,
            name=names.get(row.speaker_id or CANDIDATE, row.agent_name),
            text=row.body,
            started_at=row.started_at,
            ended_at=row.ended_at,
            phase=row.phase or "",
            is_moderator=row.speaker_id is not None and row.speaker_id == moderator_id,
            is_fixed=row.is_fixed_line,
            interrupted_by=row.interrupted_by,
            long_pauses=row.long_pauses,
        )
        for row in rows
    ]
    ended_at = max((line.ended_at for line in lines), default=None)
    events: list[Event] = []
    if ended_at is not None:
        typed = await session.scalars(
            select(ChatMessage).where(
                ChatMessage.session_id == voice.id,
                ChatMessage.sender == CANDIDATE,
                ChatMessage.sent_at <= ended_at,
                ChatMessage.deleted_at.is_(None),
            )
        )
        lines += [
            Line(
                id=message.id,
                speaker_id=CANDIDATE,
                name=names[CANDIDATE],
                text=message.body,
                started_at=message.sent_at,
                ended_at=message.sent_at,
                phase=_phase_at(lines, message.sent_at),
                is_typed=True,
            )
            for message in typed
        ]
        lines.sort(key=lambda line: line.started_at)
        found = await session.scalars(
            select(InterviewEvent)
            .where(
                InterviewEvent.session_id == voice.id,
                InterviewEvent.type.in_(["discussion", "control", "system"]),
                InterviewEvent.happened_at <= ended_at,
                InterviewEvent.deleted_at.is_(None),
            )
            .order_by(InterviewEvent.happened_at)
        )
        events = [Event(row.category, row.detail, row.happened_at) for row in found]

    ledger = voice.discussion_ledger
    points = (ledger or {}).get("points", [])
    return Discussion(
        lines=lines,
        events=events,
        names=names,
        share_min=round_["target_share_min"],
        share_max=round_["target_share_max"],
        has_ledger=ledger is not None,
        points=sum(point["speaker_id"] == CANDIDATE for point in points),
        answered_in=[
            answer["line_id"]
            for answer in (ledger or {}).get("answers", [])
            if answer["speaker_id"] == CANDIDATE
        ],
        repeats=len((ledger or {}).get("repeats", [])),
        off_topic=len((ledger or {}).get("off_topic_line_ids", [])),
        summarised=(voice.discussion_summary or {}).get("candidate_summarised"),
    )


def _phase_at(lines: Sequence[Line], at: datetime) -> str:
    before = [line.phase for line in lines if not line.is_typed]
    started = [
        line.phase for line in lines if not line.is_typed and line.started_at <= at
    ]
    return started[-1] if started else before[0]


async def has_abuse(session: AsyncSession, voice: VoiceSession) -> bool:
    """Whether the candidate was abusive during the discussion."""
    ended_at = (
        select(func.max(TranscriptLine.ended_at))
        .where(
            TranscriptLine.session_id == voice.id,
            TranscriptLine.phase.in_(DISCUSSION_PHASES),
            TranscriptLine.deleted_at.is_(None),
        )
        .scalar_subquery()
    )
    return bool(
        await session.scalar(
            select(
                exists().where(
                    InterviewEvent.session_id == voice.id,
                    InterviewEvent.type == "guardrail",
                    InterviewEvent.category == ABUSIVE,
                    InterviewEvent.happened_at <= ended_at,
                    InterviewEvent.deleted_at.is_(None),
                )
            )
        )
    )


# Starting to score


async def _add_version(
    session: AsyncSession, voice: VoiceSession, *, actor_id: str | None
) -> DiscussionEvaluation:
    """A new version that becomes the current one. The caller commits."""
    invitation = await session.get(InterviewInvitation, voice.invitation_id)
    saved = (invitation.group_discussion if invitation else None) or {}
    setup = DiscussionSetup.model_validate(saved)
    rubric = await _get_rubric(session)
    weights = {one["code"]: one["weight"] for one in rubric.competencies}
    if setup.competency_weights is not None:
        weights = {str(code): value for code, value in setup.competency_weights.items()}
    latest = await session.scalar(
        select(func.max(DiscussionEvaluation.version)).where(
            DiscussionEvaluation.session_id == voice.id
        )
    )
    current = await _get_current(session, voice.id, for_update=True)
    if current is not None:
        current.is_current = False
        current.mark_updated(actor_id)
        # Only one can be current
        await session.flush()
    evaluation = DiscussionEvaluation(
        id=generate_id(),
        organisation_id=voice.organisation_id,
        session_id=voice.id,
        rubric_id=rubric.id,
        version=(latest or 0) + 1,
        status=EvaluationStatus.PROCESSING,
        weights=weights,
        # Only used when the discussion was a part of an interview, as older ones were
        round_weight=saved.get("round_weight", DEFAULT_ROUND_WEIGHT),
        model=scoring_settings.model,
        prompt_version=PROMPT_VERSION,
        # What a person decided about counting stays
        is_counted=current.is_counted if current is not None else True,
        counting_reason=current.counting_reason if current is not None else "",
    )
    evaluation.mark_created(actor_id)
    session.add(evaluation)
    await session.flush()
    await add_job(
        session,
        kind=EVALUATE_JOB,
        subject_type=EVALUATION_SUBJECT,
        subject_id=evaluation.id,
        organisation_id=voice.organisation_id,
        actor_id=actor_id,
    )
    return evaluation


async def queue_first(session: AsyncSession, voice: VoiceSession) -> None:
    """Score the discussion of a call that has just ended. The caller commits.

    The team can let a candidate go on after a stop. What the discussion had until then
    is scored already, so it is scored again only when it went on.
    """
    current = await _get_current(session, voice.id)
    scored_at = current.created_at if current is not None else None
    if await _was_held(session, voice, after=scored_at) and await _has_consent(
        session, voice
    ):
        await _add_version(session, voice, actor_id=None)


async def _get_current(
    session: AsyncSession, session_id: str, *, for_update: bool = False
) -> DiscussionEvaluation | None:
    query = select(DiscussionEvaluation).where(
        DiscussionEvaluation.session_id == session_id,
        DiscussionEvaluation.is_current,
        DiscussionEvaluation.deleted_at.is_(None),
    )
    return await session.scalar(query.with_for_update() if for_update else query)


async def is_scored(session: AsyncSession, session_id: str) -> bool:
    return await _get_current(session, session_id) is not None


# For the worker


async def lock_evaluation(
    session: AsyncSession, evaluation_id: str
) -> DiscussionEvaluation | None:
    return await session.scalar(
        select(DiscussionEvaluation)
        .where(
            DiscussionEvaluation.id == evaluation_id,
            DiscussionEvaluation.deleted_at.is_(None),
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    )


async def save_pass(
    session: AsyncSession, evaluation_id: str, checked: CheckedPass
) -> None:
    evaluation = await lock_evaluation(session, evaluation_id)
    if evaluation is not None and evaluation.status == EvaluationStatus.PROCESSING:
        evaluation.passes = [*evaluation.passes, checked.model_dump(mode="json")]
        evaluation.mark_updated(None)


async def set_failed(
    session: AsyncSession, evaluation_id: str
) -> tuple[str | None, str | None]:
    """A failed new try gives the place back to the score that was there before.

    Returns the attempt and its organisation, or nothing when it has not failed now.
    """
    evaluation = await lock_evaluation(session, evaluation_id)
    if evaluation is None or evaluation.status != EvaluationStatus.PROCESSING:
        return None, None
    evaluation.status = EvaluationStatus.FAILED
    evaluation.mark_updated(None)
    before = await session.scalar(
        select(DiscussionEvaluation)
        .where(
            DiscussionEvaluation.session_id == evaluation.session_id,
            DiscussionEvaluation.version < evaluation.version,
            DiscussionEvaluation.status.in_(
                [EvaluationStatus.READY, EvaluationStatus.INSUFFICIENT]
            ),
            DiscussionEvaluation.deleted_at.is_(None),
        )
        .order_by(DiscussionEvaluation.version.desc())
        .limit(1)
        .with_for_update()
    )
    if before is not None and evaluation.is_current:
        evaluation.is_current = False
        await session.flush()
        before.is_current = True
        before.mark_updated(None)
    attempt_id = await session.scalar(
        select(VoiceSession.attempt_id).where(VoiceSession.id == evaluation.session_id)
    )
    return attempt_id, evaluation.organisation_id


# For the hiring team


@dataclass
class _Found:
    voice: VoiceSession
    round_: dict[str, Any]


async def _find(
    session: AsyncSession,
    context: AuthContext,
    session_id: str,
    *,
    for_update: bool = False,
) -> _Found:
    query = select(VoiceSession).where(
        VoiceSession.id == session_id,
        VoiceSession.organisation_id == context.organisation_id,
        VoiceSession.deleted_at.is_(None),
    )
    if for_update:
        query = query.with_for_update()
    voice = await session.scalar(query)
    if voice is None:
        raise NotFoundError
    # Also checks that the candidate is assigned to this person
    await candidate_service.get_application(session, context, voice.application_id)
    round_ = find_round(voice)
    if round_ is None:
        raise NotFoundError
    return _Found(voice, round_)


def _record(
    session: AsyncSession,
    context: AuthContext,
    voice: VoiceSession,
    action: AuditAction,
    *,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
) -> None:
    record_event(
        session,
        action=action,
        entity_type="application",
        entity_id=voice.application_id,
        organisation_id=voice.organisation_id,
        actor_id=context.user.id,
        actor_label=context.user.name,
        before=before,
        after={"session_id": voice.id, **(after or {})},
    )


async def score_again(
    session: AsyncSession, context: AuthContext, session_id: str
) -> ScoringStarted:
    """A new version. The one before stays readable, with the changes of people."""
    voice = (await _find(session, context, session_id, for_update=True)).voice
    if voice.status in RUNNING_STATUSES:
        raise DiscussionScoreConflictError(
            DiscussionScoreMessage.NOT_ENDED, "not_ended"
        )
    if not await _was_held(session, voice):
        raise NotFoundError
    if not await _has_consent(session, voice):
        raise DiscussionScoreConflictError(
            DiscussionScoreMessage.NO_CONSENT, "no_consent"
        )
    current = await _get_current(session, voice.id)
    if (
        current is not None
        and current.status == EvaluationStatus.PROCESSING
        and await _has_job(session, current.id)
    ):
        raise DiscussionScoreConflictError(DiscussionScoreMessage.RUNNING, "running")
    evaluation = await _add_version(session, voice, actor_id=context.user.id)
    _record(
        session,
        context,
        voice,
        AuditAction.REQUESTED,
        after={"version": evaluation.version},
    )
    result = ScoringStarted(
        version=evaluation.version, status=EvaluationStatus.PROCESSING
    )
    await session.commit()
    return result


async def _has_job(session: AsyncSession, evaluation_id: str) -> bool:
    """Without one, for example after a crash, a person can start it again."""
    return bool(
        await session.scalar(
            select(
                exists().where(
                    BackgroundJob.kind == EVALUATE_JOB,
                    BackgroundJob.subject_id == evaluation_id,
                    BackgroundJob.status.in_([JobStatus.QUEUED, JobStatus.RUNNING]),
                    BackgroundJob.deleted_at.is_(None),
                )
            )
        )
    )


async def _list_scores(
    session: AsyncSession, evaluation_id: str
) -> list[CompetencyScore]:
    rows = await session.scalars(
        select(CompetencyScore).where(
            CompetencyScore.evaluation_id == evaluation_id,
            CompetencyScore.deleted_at.is_(None),
        )
    )
    order = list(Competency)
    return sorted(rows, key=lambda row: order.index(Competency(row.competency)))


def _final(row: CompetencyScore) -> Decimal:
    return row.score if row.override_score is None else row.override_score


async def override_competency(
    session: AsyncSession,
    context: AuthContext,
    session_id: str,
    competency: Competency,
    data: OverrideUpdate,
) -> DiscussionScoreRead:
    """What the AI gave stays next to it, so that both can be compared later."""
    voice = (await _find(session, context, session_id)).voice
    evaluation = await _get_current(session, voice.id, for_update=True)
    if evaluation is None or evaluation.status != EvaluationStatus.READY:
        raise DiscussionScoreConflictError(
            DiscussionScoreMessage.NOT_READY, "not_ready"
        )
    rows = await _list_scores(session, evaluation.id)
    row = next((one for one in rows if one.competency == competency), None)
    if row is None:
        raise NotFoundError
    if data.score is None and row.override_score is None:
        raise DiscussionScoreConflictError(
            DiscussionScoreMessage.NOTHING_CHANGED, "nothing_changed"
        )
    before = {"score": float(_final(row)), "overall": _to_float(evaluation.overall)}
    row.override_score = data.score
    row.override_reason = "" if data.score is None else data.reason
    row.overridden_by = None if data.score is None else context.user.id
    row.overridden_at = None if data.score is None else datetime.now(UTC)
    row.mark_updated(context.user.id)
    overall = utils.average((_final(one), one.weight) for one in rows)
    evaluation.overall = overall
    evaluation.band = utils.find_band(overall)
    evaluation.mark_updated(context.user.id)
    _record(
        session,
        context,
        voice,
        AuditAction.OVERRIDDEN,
        before=before,
        after={
            "version": evaluation.version,
            "competency": competency,
            "score": float(_final(row)),
            "ai_score": float(row.score),
            "overall": float(overall),
            "reason": data.reason,
        },
    )
    await session.commit()
    return await read_score(session, context, session_id)


async def change_counting(
    session: AsyncSession,
    context: AuthContext,
    session_id: str,
    data: CountingUpdate,
) -> DiscussionScoreRead:
    voice = (await _find(session, context, session_id)).voice
    evaluation = await _get_current(session, voice.id, for_update=True)
    if evaluation is None:
        raise DiscussionScoreConflictError(
            DiscussionScoreMessage.NOT_READY, "not_ready"
        )
    before = {"is_counted": evaluation.is_counted}
    evaluation.is_counted = data.is_counted
    evaluation.counting_reason = data.reason
    evaluation.mark_updated(context.user.id)
    _record(
        session,
        context,
        voice,
        AuditAction.COUNTING_CHANGED,
        before=before,
        after={"is_counted": data.is_counted, "reason": data.reason},
    )
    await session.commit()
    return await read_score(session, context, session_id)


async def read_score(
    session: AsyncSession, context: AuthContext, session_id: str
) -> DiscussionScoreRead:
    found = await _find(session, context, session_id)
    voice, round_ = found.voice, found.round_
    application = await candidate_service.get_application(
        session, context, voice.application_id
    )
    is_visible = await report_service.can_see_marks(session, context, application)
    versions = (
        await session.execute(
            select(DiscussionEvaluation, DiscussionRubric)
            .join(
                DiscussionRubric, DiscussionRubric.id == DiscussionEvaluation.rubric_id
            )
            .where(
                DiscussionEvaluation.session_id == voice.id,
                DiscussionEvaluation.organisation_id == context.organisation_id,
                DiscussionEvaluation.deleted_at.is_(None),
            )
            .order_by(DiscussionEvaluation.version.desc())
        )
    ).all()
    current = next((row for row in versions if row[0].is_current), None)
    recordings = await recording_service.list_parts(session, voice.id)
    summary = voice.discussion_summary or {}

    score = None
    if current is not None and is_visible:
        evaluation, rubric = current
        discussion = await load_discussion(session, voice)
        score = await _read_version(
            session,
            evaluation,
            rubric,
            discussion,
            recordings.playable,
            has_round=await _has_round(session, voice),
            own_round=is_own_round(voice),
        )
    return DiscussionScoreRead(
        state=await _find_state(session, voice, current[0] if current else None),
        marks_hidden=not is_visible,
        can_change="candidates.update" in context.permissions
        and application.withdrawn_at is None,
        topic=round_["topic"],
        duration_s=summary.get("duration_s", 0),
        has_finished=summary.get("has_finished", False),
        target_share_min=round_["target_share_min"],
        target_share_max=round_["target_share_max"],
        speaking=[
            SpeakingShare(
                speaker_id=one["speaker_id"],
                name=one["name"],
                is_candidate=one["speaker_id"] == CANDIDATE,
                is_moderator=one["is_moderator"],
                speaking_s=one["speaking_s"],
                share=one["share"],
                turns=one["turns"],
            )
            for one in summary.get("speakers", [])
        ],
        score=score,
        versions=[
            VersionRead(
                version=evaluation.version,
                status=EvaluationStatus(evaluation.status),
                overall=_to_float(evaluation.overall),
                band=Band(evaluation.band) if evaluation.band else None,
                model=evaluation.model,
                prompt_version=evaluation.prompt_version,
                rubric_version=rubric.version,
                created_at=evaluation.created_at,
                is_current=evaluation.is_current,
            )
            for evaluation, rubric in versions
        ]
        if is_visible
        else [],
        recordings=recordings.listed.items,
        skipped_recordings=recordings.listed.skipped,
    )


async def _find_state(
    session: AsyncSession, voice: VoiceSession, current: DiscussionEvaluation | None
) -> ScoringState:
    if current is not None:
        return ScoringState(current.status)
    if voice.status not in RUNNING_STATUSES and not await _has_consent(session, voice):
        return ScoringState.NO_CONSENT
    if voice.status not in RUNNING_STATUSES and not await _was_held(session, voice):
        # They left before anybody spoke
        return ScoringState.INSUFFICIENT
    return ScoringState.WAITING


async def _has_round(session: AsyncSession, voice: VoiceSession) -> bool:
    """Without a campaign there is no round, and so no score it could count in."""
    return bool(
        await session.scalar(
            select(InterviewInvitation.step_id.is_not(None)).where(
                InterviewInvitation.id == voice.invitation_id
            )
        )
    )


def _to_float(value: Decimal | None) -> float | None:
    return None if value is None else float(value)


async def _read_version(
    session: AsyncSession,
    evaluation: DiscussionEvaluation,
    rubric: DiscussionRubric,
    discussion: Discussion,
    parts: Sequence[InterviewRecording],
    *,
    has_round: bool,
    own_round: bool,
) -> ScoreRead:
    scores = await _list_scores(session, evaluation.id)
    metrics = (
        await session.scalars(
            select(DiscussionMetric).where(
                DiscussionMetric.evaluation_id == evaluation.id,
                DiscussionMetric.deleted_at.is_(None),
            )
        )
    ).all()
    people = await _load_names(session, [row.overridden_by for row in scores])
    described = {one["code"]: one for one in rubric.competencies}
    lines = {line.id: line for line in discussion.lines}
    start = discussion.lines[0].started_at if discussion.lines else None

    def locate(line_id: str) -> QuotedLine | None:
        line = lines.get(line_id)
        if line is None or start is None:
            return None
        moment = recording_utils.find_moment(parts, line.started_at)
        return QuotedLine(
            line_id=line.id,
            speaker_id=None if line.speaker_id == CANDIDATE else line.speaker_id,
            name=line.name,
            at=utils.format_offset((line.started_at - start).total_seconds()),
            moment=MomentRead(
                recording_id=moment.recording_id, offset_ms=moment.offset_ms
            )
            if moment
            else None,
        )

    def read_competency(row: CompetencyScore) -> CompetencyRead:
        about = described.get(row.competency, {})
        return CompetencyRead(
            code=Competency(row.competency),
            name=about.get("name", row.competency),
            description=about.get("description", ""),
            weight=row.weight,
            score=float(_final(row)),
            original_score=float(row.score),
            ai_scores=row.ai_scores,
            ai_score=float(row.ai_score),
            metric_score=_to_float(row.metric_score),
            anchor=row.anchor,
            confidence=Confidence(row.confidence),
            needs_review=row.needs_review and row.override_score is None,
            evidence=[
                EvidenceRead(**place.model_dump(), quote=item["quote"], why=item["why"])
                for item in row.evidence
                if (place := locate(item["line_id"])) is not None
            ],
            rationale=row.rationale,
            override=OverrideRead(
                score=float(row.override_score),
                reason=row.override_reason,
                by=people.get(row.overridden_by or ""),
                at=row.overridden_at,
            )
            if row.override_score is not None and row.overridden_at is not None
            else None,
        )

    is_ready = evaluation.status == EvaluationStatus.READY
    overall = evaluation.overall
    weight = FULL_SHARE if own_round else evaluation.round_weight
    order = list(Metric)
    competencies = [read_competency(row) for row in scores]
    return ScoreRead(
        version=evaluation.version,
        status=EvaluationStatus(evaluation.status),
        rubric_version=rubric.version,
        created_at=evaluation.created_at,
        overall=_to_float(overall),
        original_overall=float(utils.average((row.score, row.weight) for row in scores))
        if scores
        else None,
        band=Band(evaluation.band) if evaluation.band else None,
        confidence=Confidence(evaluation.confidence) if evaluation.confidence else None,
        coverage=[Coverage(code) for code in evaluation.coverage],
        flags=[Flag(code) for code in evaluation.flags],
        needs_review=Flag.ABUSIVE in evaluation.flags
        or any(one.needs_review for one in competencies),
        round=RoundPart(
            weight=weight,
            mark=utils.to_mark(overall) if overall is not None else None,
            is_counted=is_ready and has_round and evaluation.is_counted and weight > 0,
            was_excluded=not evaluation.is_counted,
            reason=evaluation.counting_reason,
        ),
        competencies=competencies,
        strengths=evaluation.strengths,
        improvements=evaluation.improvements,
        signals=[
            SignalRead(
                code=Metric(row.name),
                value=_to_float(row.value),
                unit=Unit(row.unit),
                is_scored=row.score is not None,
                competency=Competency(row.competency) if row.competency else None,
                score=_to_float(row.score),
                opportunities=row.opportunities,
            )
            for row in sorted(metrics, key=lambda row: order.index(Metric(row.name)))
        ],
        notable_moments=[
            NotableMoment(**place.model_dump(), title=item["title"], why=item["why"])
            for item in evaluation.notable_moments
            if (place := locate(item["line_id"])) is not None
        ],
    )


async def _load_names(
    session: AsyncSession, user_ids: Collection[str | None]
) -> dict[str, str]:
    wanted = {one for one in user_ids if one is not None}
    if not wanted:
        return {}
    rows = await session.execute(
        select(AppUser.id, AppUser.name).where(AppUser.id.in_(wanted))
    )
    return {user_id: name for user_id, name in rows}
