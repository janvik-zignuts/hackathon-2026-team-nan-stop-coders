"""Camera checks of voice interviews: who may watch, what was noticed, and reviews.

The proctor worker looks at the camera and sends events here. A person reviews them. They
never change a mark or a stage.
"""

import asyncio
import json
import logging
import time
from collections.abc import Sequence
from dataclasses import asdict
from datetime import UTC, datetime, timedelta

from redis.exceptions import RedisError
from sqlalchemy import ColumnElement, case, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from proctor_worker.contract import (
    ROOMS_KEY,
    SNAPSHOT_TYPES,
    EventBatch,
    EventMode,
    EventType,
    EvidenceState,
    ProctoringConfig,
    ProctoringSettings,
    ScanResult,
    ScanStatus,
    SessionState,
    Severity,
    StateAnswer,
    StateReport,
)
from src.audit.service import record_event
from src.auth.service import AuthContext
from src.background_jobs.service import add_job
from src.candidates import service as candidate_service
from src.candidates.models import Application
from src.exceptions import AppError, NotFoundError
from src.livekit import client as livekit_client
from src.organisations.models import OrganisationSettings
from src.proctoring.constants import (
    EVENT_SUBJECT,
    EVIDENCE_MIME_TYPE,
    MAX_EVENTS_PER_SESSION,
    OPEN_STATES,
    PROCTOR_WAIT,
    SCAN_MARGIN,
    STRONG_TYPES,
    TIMELINE_OVERLAP,
    UPLOAD_JOB,
    WEAK_TYPES,
    AuditAction,
    EventSource,
    ReviewState,
)
from src.proctoring.models import ProctoringEvent, ProctoringSession
from src.proctoring.schemas import (
    EventCount,
    IntegrityReview,
    IntegritySummary,
    InterviewCameraChecks,
    ProctoringOptions,
    RecordingPlace,
    ReferencePhoto,
    ScanCheck,
    Timeline,
    TimelineItem,
)
from src.proctoring.utils import find_setup, is_available
from src.recordings import service as recording_service
from src.recordings.models import InterviewRecording
from src.recordings.utils import find_moment
from src.redis import client as redis_client
from src.storage import client as storage_client
from src.voice_interviews.constants import (
    INTEGRITY_EVENTS,
    RUNNING_STATUSES,
    BrowserEvent,
    ReviewResult,
    SessionStatus,
)
from src.voice_interviews.models import (
    InterviewEvent,
    InterviewInvitation,
    VoiceSession,
)

logger = logging.getLogger(__name__)

_PAGE_REVIEWS = {
    ReviewState.CONFIRMED: ReviewResult.CONCERN,
    ReviewState.DISMISSED: ReviewResult.NO_PROBLEM,
}
_REVIEW_STATES = {result: state for state, result in _PAGE_REVIEWS.items()}


def get_options() -> ProctoringOptions:
    return ProctoringOptions(can_proctor=is_available(), standard=ProctoringSettings())


async def get_retention_days(
    session: AsyncSession, organisation_id: str, settings: ProctoringSettings
) -> int:
    """Pictures are never kept longer than the other data of the organisation."""
    of_organisation = await session.scalar(
        select(OrganisationSettings.retention_days).where(
            OrganisationSettings.organisation_id == organisation_id,
            OrganisationSettings.deleted_at.is_(None),
        )
    )
    return min(settings.retention_days, of_organisation or settings.retention_days)


async def _find(
    session: AsyncSession, session_id: str, *, for_update: bool = False
) -> ProctoringSession | None:
    query = select(ProctoringSession).where(
        ProctoringSession.session_id == session_id,
        ProctoringSession.deleted_at.is_(None),
    )
    if for_update:
        query = query.with_for_update().execution_options(populate_existing=True)
    return await session.scalar(query)


# The start and the end of a call. The callers in voice_interviews commit


async def create_session(
    session: AsyncSession,
    voice: VoiceSession,
    invitation: InterviewInvitation,
    application: Application,
) -> None:
    """Keep what applies to this call, also when nobody will watch and why."""
    checks = find_setup(invitation, application, voice.plan["mode"])
    if checks is None:
        return
    days = await get_retention_days(session, voice.organisation_id, checks.settings)
    settings = checks.settings.model_copy(update={"retention_days": days})
    row = ProctoringSession(
        organisation_id=voice.organisation_id,
        session_id=voice.id,
        status=checks.state,
        settings=settings.model_dump(mode="json"),
    )
    row.mark_created(None)
    session.add(row)
    await session.flush()


async def prepare_join(
    session: AsyncSession,
    voice: VoiceSession,
    invitation: InterviewInvitation,
    application: Application,
) -> ProctoringSession | None:
    """Return the row when a proctor should come to the room, or None."""
    row = await _find(session, voice.id, for_update=True)
    if row is None:
        return None
    checks = find_setup(invitation, application, voice.plan["mode"])
    if checks is None or checks.state != SessionState.WAITING:
        # Such as help that was approved since then. Nobody waits for a scan any more
        row.scan_due_at = None
        return None
    now = datetime.now(UTC)
    if row.status not in OPEN_STATES:
        # The team let the candidate go on after a problem
        row.status = SessionState.WAITING
        row.ended_at = None
        row.mark_updated(None)
    if (
        row.settings["is_scan_required"]
        and row.agent_sent_at is None
        and voice.status == SessionStatus.READY
    ):
        is_watched = (
            row.last_seen_at is not None and row.last_seen_at > now - PROCTOR_WAIT
        )
        row.scan_due_at = now + (_scan_time(row) if is_watched else PROCTOR_WAIT)
        if not is_watched:
            row.status = SessionState.WAITING
        row.mark_updated(None)
    return row


def needs_scan(row: ProctoringSession, voice: VoiceSession) -> bool:
    """Whether the interviewer still waits for the look around the room."""
    return (
        row.scan_due_at is not None
        and row.agent_sent_at is None
        and voice.status == SessionStatus.READY
    )


def _scan_time(row: ProctoringSession) -> timedelta:
    return timedelta(seconds=row.settings["scan_seconds"]) + SCAN_MARGIN


async def request_proctor(session_id: str) -> None:
    """Put the room on the list of the workers. The interview goes on without them."""
    try:
        redis = redis_client.get_redis()
        await redis.hsetnx(ROOMS_KEY, session_id, str(time.time()))
    except (RedisError, OSError) as exc:
        logger.error("No proctor asked for: %s", type(exc).__name__)


async def finish(session: AsyncSession, session_id: str) -> None:
    """The interview is over. Checks that never started count as not available."""
    await session.execute(
        update(ProctoringSession)
        .where(
            ProctoringSession.session_id == session_id,
            ProctoringSession.status.in_(OPEN_STATES),
        )
        .values(
            status=case(
                (ProctoringSession.started_at.is_(None), SessionState.UNAVAILABLE),
                else_=SessionState.FINISHED,
            ),
            ended_at=datetime.now(UTC),
            updated_by=None,
        )
        .execution_options(synchronize_session=False)
    )


# The scan before the interview


async def check_scan(session: AsyncSession, voice: VoiceSession) -> ScanCheck:
    """Send the interviewer when the scan is done or takes too long. Commits."""
    session_id = voice.id
    await send_interviewer(session, session_id)
    row = await _find(session, session_id)
    if row is None:
        return ScanCheck(is_interviewer_sent=True, is_scanning=False, result=None)
    await session.refresh(voice)
    return ScanCheck(
        is_interviewer_sent=not needs_scan(row, voice),
        is_scanning=row.status == SessionState.SCANNING,
        result=ScanResult.model_validate(row.scan_result) if row.scan_result else None,
    )


async def send_interviewer(session: AsyncSession, session_id: str) -> None:
    """Send one interviewer, once the scan has a result or its time is over. Commits.

    Several requests can come at the same time. Whoever saves `agent_sent_at` sends.
    """
    row = await _find(session, session_id, for_update=True)
    voice = await session.get(VoiceSession, session_id, populate_existing=True)
    now = datetime.now(UTC)
    if row is None or voice is None or not needs_scan(row, voice):
        return await session.commit()
    is_due = row.status not in OPEN_STATES or (
        row.scan_due_at is not None and row.scan_due_at <= now
    )
    if row.scan_result is None and not is_due:
        return await session.commit()
    if row.scan_result is None:
        row.scan_result = ScanResult(status=ScanStatus.SKIPPED).model_dump(mode="json")
    row.agent_sent_at = now
    row.mark_updated(None)
    room = voice.room
    await session.commit()
    try:
        await livekit_client.open_room_with_agent(
            room, json.dumps({"interview_id": session_id})
        )
    except AppError as exc:
        logger.warning("Interviewer not sent: %s", type(exc).__name__)
        # The next check tries again
        await session.execute(
            update(ProctoringSession)
            .where(ProctoringSession.session_id == session_id)
            .values(agent_sent_at=None, updated_by=None)
            .execution_options(synchronize_session=False)
        )
        await session.commit()


# The proctor worker


async def _load(
    session: AsyncSession, session_id: str, *, for_update: bool = False
) -> tuple[ProctoringSession, VoiceSession, bool]:
    """The row, the call, and whether a proctor may be in the room now."""
    row = await _find(session, session_id, for_update=for_update)
    found = (
        await session.execute(
            select(VoiceSession, Application.camera_off)
            .join(Application, Application.id == VoiceSession.application_id)
            .where(VoiceSession.id == session_id, VoiceSession.deleted_at.is_(None))
        )
    ).one_or_none()
    if row is None or found is None:
        raise NotFoundError
    voice, is_excused = found
    is_running = (
        row.status in OPEN_STATES
        and voice.status in RUNNING_STATUSES
        # Help that was approved during the call counts at once
        and not is_excused
    )
    return row, voice, is_running


async def read_config(session: AsyncSession, session_id: str) -> ProctoringConfig:
    row, voice, is_running = await _load(session, session_id)
    has_photo = await session.scalar(
        select(ProctoringEvent.id)
        .where(
            ProctoringEvent.session_id == session_id,
            ProctoringEvent.type == EventType.REFERENCE_PHOTO,
        )
        .limit(1)
    )
    return ProctoringConfig(
        is_running=is_running,
        room=voice.room,
        candidate_identity=livekit_client.get_candidate_identity(session_id),
        settings=ProctoringSettings.model_validate(row.settings),
        needs_scan=needs_scan(row, voice) and row.scan_result is None,
        has_reference_photo=has_photo is not None,
        frames=row.frames,
        camera_off_ms=row.camera_off_ms,
    )


async def save_state(
    session: AsyncSession, session_id: str, report: StateReport
) -> StateAnswer:
    """The proctor reports every few seconds, and learns whether to go on. Commits."""
    row, voice, is_running = await _load(session, session_id, for_update=True)
    now = datetime.now(UTC)
    row.worker_id = report.worker_id
    row.last_seen_at = now
    row.started_at = row.started_at or now
    # A late report of an earlier worker must not lower them
    row.frames = max(row.frames, report.frames)
    row.camera_off_ms = max(row.camera_off_ms, report.camera_off_ms)
    row.average_ms = report.average_ms or row.average_ms
    is_first_scan = (
        report.status == SessionState.SCANNING and row.status == SessionState.WAITING
    )
    if is_first_scan and needs_scan(row, voice):
        row.scan_due_at = now + _scan_time(row)
    if report.scan_result is not None and row.scan_result is None:
        row.scan_result = report.scan_result.model_dump(mode="json")
    mode = {
        SessionState.SCANNING: EventMode.SCAN,
        SessionState.LIVE: EventMode.LIVE,
    }.get(report.status)
    if mode is not None and mode not in row.modes:
        row.modes = [*row.modes, mode]
    if not is_running or report.status == SessionState.FINISHED:
        row.status = SessionState.FINISHED
        row.ended_at = row.ended_at or now
    else:
        row.status = report.status
    row.mark_updated(None)
    is_waiting = needs_scan(row, voice)
    is_scan_over = row.scan_result is not None or row.status not in OPEN_STATES
    await session.commit()
    if is_waiting and is_scan_over:
        await send_interviewer(session, session_id)
    return StateAnswer(
        is_running=is_running, needs_scan=is_waiting and not is_scan_over
    )


async def save_events(
    session: AsyncSession, session_id: str, batch: EventBatch
) -> None:
    """Save each event once, with a job for its picture. Commits."""
    row, voice, _ = await _load(session, session_id)
    count = await session.scalar(
        select(func.count())
        .select_from(ProctoringEvent)
        .where(ProctoringEvent.session_id == session_id)
    )
    if (count or 0) + len(batch.events) > MAX_EVENTS_PER_SESSION:
        logger.warning("Interview %s has too many events", session_id)
        return
    now = datetime.now(UTC)
    expires_at = now + timedelta(days=row.settings["retention_days"])
    saved = await session.scalars(
        insert(ProctoringEvent)
        .values(
            [
                {
                    "id": event.id,
                    "organisation_id": voice.organisation_id,
                    "session_id": session_id,
                    "proctoring_session_id": row.id,
                    "type": event.type,
                    "severity": event.severity,
                    "mode": event.mode,
                    "occurred_at": min(event.occurred_at, now),
                    "episode_id": event.episode_id,
                    "duration_ms": event.duration_ms,
                    "details": event.details,
                    "evidence_status": (
                        EvidenceState.PENDING
                        if event.has_picture
                        else EvidenceState.NONE
                    ),
                    "expires_at": expires_at if event.has_picture else None,
                }
                for event in batch.events
            ]
        )
        .on_conflict_do_nothing(index_elements=["id"])
        .returning(ProctoringEvent.id)
    )
    new_ids = set(saved.all())
    for event in batch.events:
        if event.has_picture and event.id in new_ids:
            await add_job(
                session,
                kind=UPLOAD_JOB,
                subject_type=EVENT_SUBJECT,
                subject_id=event.id,
                organisation_id=voice.organisation_id,
                actor_id=None,
            )
    await session.commit()


# The hiring team


async def get_interview(
    session: AsyncSession,
    context: AuthContext,
    session_id: str,
    *,
    for_update: bool = False,
) -> VoiceSession:
    """A call this person may see. Anything else gives the same 404."""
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
    return voice


_SHOWN_ON_PAGE = (*INTEGRITY_EVENTS, BrowserEvent.MICROPHONE_MUTED)


def _is_page_event(session_id: str) -> tuple[ColumnElement[bool], ...]:
    return (
        InterviewEvent.session_id == session_id,
        InterviewEvent.category.in_(_SHOWN_ON_PAGE),
        InterviewEvent.type.in_(("integrity", "control")),
        InterviewEvent.deleted_at.is_(None),
    )


def _page_severity(kind: str) -> Severity:
    # Muting is normal, and even asked for in a noisy room
    return Severity.INFO if kind == BrowserEvent.MICROPHONE_MUTED else Severity.WARNING


def _suggests_review(kind: str, severity: str, review: str) -> bool:
    is_strong = kind in STRONG_TYPES or (
        severity == Severity.CRITICAL and kind not in WEAK_TYPES
    )
    return is_strong and review != ReviewState.DISMISSED


async def list_camera_checks(
    session: AsyncSession, organisation_id: str, application_id: str
) -> list[InterviewCameraChecks]:
    """Each interview of an application whose box was ticked, the oldest first.

    The caller has checked that the person may see this application.
    """
    rows = (
        await session.scalars(
            select(ProctoringSession)
            .join(VoiceSession, VoiceSession.id == ProctoringSession.session_id)
            .where(
                VoiceSession.application_id == application_id,
                VoiceSession.organisation_id == organisation_id,
                VoiceSession.deleted_at.is_(None),
                ProctoringSession.deleted_at.is_(None),
            )
            .order_by(VoiceSession.created_at, VoiceSession.id)
        )
    ).all()
    if not rows:
        return []
    found = await session.execute(
        select(
            ProctoringEvent.session_id,
            ProctoringEvent.type,
            ProctoringEvent.severity,
            ProctoringEvent.review_status,
            func.count(),
        )
        .where(
            ProctoringEvent.session_id.in_([row.session_id for row in rows]),
            ProctoringEvent.type.not_in(SNAPSHOT_TYPES),
            ProctoringEvent.deleted_at.is_(None),
        )
        .group_by(
            ProctoringEvent.session_id,
            ProctoringEvent.type,
            ProctoringEvent.severity,
            ProctoringEvent.review_status,
        )
    )
    counts: dict[str, dict[tuple[str, str], int]] = {}
    unreviewed: dict[str, int] = {}
    suggested: set[str] = set()
    for session_id, kind, severity, review, count in found:
        of_session = counts.setdefault(session_id, {})
        of_session[kind, severity] = of_session.get((kind, severity), 0) + count
        if review == ReviewState.UNREVIEWED:
            unreviewed[session_id] = unreviewed.get(session_id, 0) + count
        if _suggests_review(kind, severity, review):
            suggested.add(session_id)
    return [
        InterviewCameraChecks(
            session_id=row.session_id,
            status=SessionState(row.status),
            is_review_suggested=row.session_id in suggested,
            critical_count=sum(
                count
                for (_, severity), count in counts.get(row.session_id, {}).items()
                if severity == Severity.CRITICAL
            ),
            unreviewed_count=unreviewed.get(row.session_id, 0),
            counts=[
                EventCount(
                    source=EventSource.CAMERA,
                    type=kind,
                    severity=Severity(severity),
                    count=count,
                )
                for (kind, severity), count in sorted(
                    counts.get(row.session_id, {}).items()
                )
            ],
            started_at=row.started_at,
            ended_at=row.ended_at,
        )
        for row in rows
    ]


async def read_summary(
    session: AsyncSession, context: AuthContext, session_id: str
) -> IntegritySummary:
    await get_interview(session, context, session_id)
    row = await _find(session, session_id)
    camera = (
        await session.execute(
            select(
                ProctoringEvent.type,
                ProctoringEvent.severity,
                ProctoringEvent.review_status,
                func.count(),
            )
            .where(
                ProctoringEvent.session_id == session_id,
                ProctoringEvent.type.not_in(SNAPSHOT_TYPES),
                ProctoringEvent.deleted_at.is_(None),
            )
            .group_by(
                ProctoringEvent.type,
                ProctoringEvent.severity,
                ProctoringEvent.review_status,
            )
        )
    ).all()
    page = (
        await session.execute(
            select(
                InterviewEvent.category,
                func.count(),
                func.count().filter(
                    InterviewEvent.review.is_(None), InterviewEvent.type == "integrity"
                ),
            )
            .where(*_is_page_event(session_id))
            .group_by(InterviewEvent.category)
        )
    ).all()
    counts: dict[tuple[str, str], int] = {}
    unreviewed = sum(waiting for _, _, waiting in page)
    is_suggested = False
    for kind, severity, review, count in camera:
        counts[kind, severity] = counts.get((kind, severity), 0) + count
        if review == ReviewState.UNREVIEWED:
            unreviewed += count
        if _suggests_review(kind, severity, review):
            is_suggested = True
    return IntegritySummary(
        status=SessionState(row.status) if row else "off",
        is_review_suggested=is_suggested,
        critical_count=sum(
            count
            for (_, severity), count in counts.items()
            if severity == Severity.CRITICAL
        ),
        unreviewed_count=unreviewed,
        counts=[
            *(
                EventCount(
                    source=EventSource.CAMERA, type=kind, severity=severity, count=count
                )
                for (kind, severity), count in sorted(counts.items())
            ),
            *(
                EventCount(
                    source=EventSource.PAGE,
                    type=kind,
                    severity=_page_severity(kind),
                    count=count,
                )
                for kind, count, _ in page
            ),
        ],
        scan=(
            ScanResult.model_validate(row.scan_result)
            if row and row.scan_result
            else None
        ),
        camera_off_seconds=row.camera_off_ms // 1000 if row else 0,
        reference_photo=await _find_photo(session, session_id) if row else None,
        started_at=row.started_at if row else None,
        ended_at=row.ended_at if row else None,
    )


async def _find_photo(session: AsyncSession, session_id: str) -> ReferencePhoto | None:
    photo = await session.scalar(
        select(ProctoringEvent)
        .where(
            ProctoringEvent.session_id == session_id,
            ProctoringEvent.type == EventType.REFERENCE_PHOTO,
            ProctoringEvent.evidence_status == EvidenceState.UPLOADED,
            ProctoringEvent.deleted_at.is_(None),
        )
        .order_by(ProctoringEvent.occurred_at)
        .limit(1)
    )
    if photo is None or photo.evidence_key is None:
        return None
    url = await storage_client.create_media_link(
        photo.evidence_key, mime_type=EVIDENCE_MIME_TYPE
    )
    return ReferencePhoto(url=url, taken_at=photo.occurred_at)


def _find_place(
    parts: Sequence[InterviewRecording], at: datetime
) -> RecordingPlace | None:
    moment = find_moment(parts, at)
    return RecordingPlace(**asdict(moment)) if moment else None


async def _read_camera_event(
    event: ProctoringEvent, parts: Sequence[InterviewRecording]
) -> TimelineItem:
    url = None
    if event.evidence_key and event.evidence_status == EvidenceState.UPLOADED:
        url = await storage_client.create_media_link(
            event.evidence_key, mime_type=EVIDENCE_MIME_TYPE
        )
    is_snapshot = event.type in SNAPSHOT_TYPES
    return TimelineItem(
        id=event.id,
        source=EventSource.CAMERA,
        type=event.type,
        severity=Severity(event.severity),
        mode=EventMode(event.mode),
        occurred_at=event.occurred_at,
        duration_ms=event.duration_ms,
        details=event.details,
        is_snapshot=is_snapshot,
        evidence_status=EvidenceState(event.evidence_status),
        snapshot_url=url,
        recording=_find_place(parts, event.occurred_at),
        can_review=not is_snapshot,
        review_status=ReviewState(event.review_status),
        review_note=event.review_note,
        reviewed_at=event.reviewed_at,
    )


def _read_page_event(
    event: InterviewEvent, parts: Sequence[InterviewRecording]
) -> TimelineItem:
    return TimelineItem(
        id=event.id,
        source=EventSource.PAGE,
        type=event.category,
        severity=_page_severity(event.category),
        mode=EventMode.LIVE,
        occurred_at=event.happened_at,
        duration_ms=None,
        details={"text": event.detail} if event.detail else {},
        is_snapshot=False,
        evidence_status=EvidenceState.NONE,
        snapshot_url=None,
        recording=_find_place(parts, event.happened_at),
        can_review=event.type == "integrity",
        review_status=(
            _REVIEW_STATES.get(ReviewResult(event.review), ReviewState.UNREVIEWED)
            if event.review
            else ReviewState.UNREVIEWED
        ),
        review_note=event.review_note,
        reviewed_at=event.reviewed_at,
    )


async def read_timeline(
    session: AsyncSession,
    context: AuthContext,
    session_id: str,
    changed_after: datetime | None,
) -> Timeline:
    """Everything that was noticed, or only what is new. The first call is audited."""
    voice = await get_interview(session, context, session_id)
    now = datetime.now(UTC)
    camera_query = select(ProctoringEvent).where(
        ProctoringEvent.session_id == session_id, ProctoringEvent.deleted_at.is_(None)
    )
    page_query = select(InterviewEvent).where(*_is_page_event(session_id))
    if changed_after is not None:
        # A row can become visible a moment after the time it carries
        since = changed_after - TIMELINE_OVERLAP
        camera_query = camera_query.where(ProctoringEvent.updated_at > since)
        page_query = page_query.where(InterviewEvent.updated_at > since)
    camera = (await session.scalars(camera_query)).all()
    page = (await session.scalars(page_query)).all()
    parts: Sequence[InterviewRecording] = ()
    if camera or page:
        parts = (await recording_service.list_parts(session, session_id)).playable
    items = [
        *await asyncio.gather(*(_read_camera_event(event, parts) for event in camera)),
        *(_read_page_event(event, parts) for event in page),
    ]
    is_live = voice.status in RUNNING_STATUSES
    if changed_after is None:
        record_event(
            session,
            action=AuditAction.OPENED,
            entity_type="application",
            entity_id=voice.application_id,
            organisation_id=voice.organisation_id,
            actor_id=context.user.id,
            actor_label=context.user.name,
            after={"session_id": session_id},
        )
        await session.commit()
    return Timeline(
        items=sorted(items, key=lambda item: (item.occurred_at, item.id)),
        is_live=is_live,
        server_now=now,
    )


async def review(
    session: AsyncSession,
    context: AuthContext,
    session_id: str,
    event_id: str,
    data: IntegrityReview,
) -> TimelineItem:
    """Keep what a person concluded. It changes no mark and no stage."""
    voice = await get_interview(session, context, session_id)
    now = datetime.now(UTC)
    note = data.note or None
    event: ProctoringEvent | InterviewEvent | None = await session.scalar(
        select(ProctoringEvent)
        .where(
            ProctoringEvent.id == event_id,
            ProctoringEvent.session_id == session_id,
            ProctoringEvent.type.not_in(SNAPSHOT_TYPES),
            ProctoringEvent.deleted_at.is_(None),
        )
        .with_for_update()
    )
    if isinstance(event, ProctoringEvent):
        event.review_status = data.status
    else:
        event = await session.scalar(
            select(InterviewEvent)
            .where(
                InterviewEvent.id == event_id,
                InterviewEvent.type == "integrity",
                *_is_page_event(session_id),
            )
            .with_for_update()
        )
        if event is None:
            raise NotFoundError
        event.review = _PAGE_REVIEWS[data.status]
    event.review_note = note
    event.reviewed_by = context.user.id
    event.reviewed_at = now
    event.mark_updated(context.user.id)
    record_event(
        session,
        action=AuditAction.REVIEWED,
        entity_type="application",
        entity_id=voice.application_id,
        organisation_id=voice.organisation_id,
        actor_id=context.user.id,
        actor_label=context.user.name,
        after={"event_id": event_id, "review": data.status},
    )
    await session.commit()
    await session.refresh(event)
    parts = (await recording_service.list_parts(session, session_id)).playable
    if isinstance(event, ProctoringEvent):
        return await _read_camera_event(event, parts)
    return _read_page_event(event, parts)
