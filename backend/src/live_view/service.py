"""Lets the hiring team watch a live interview. Every viewing is on record."""

import asyncio
import logging
from collections import defaultdict
from collections.abc import Collection
from datetime import UTC, datetime

from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.attempts.models import Attempt
from src.audit.service import SYSTEM_ACTOR, record_event
from src.auth.models import AppUser
from src.auth.service import AuthContext
from src.campaigns.models import CampaignReviewer
from src.candidates.models import Application
from src.exceptions import AppError, NotFoundError
from src.jobs.models import Job
from src.live_view.config import live_view_settings
from src.live_view.constants import (
    CONFIRM_SECONDS,
    MIN_CONSENT_VERSION,
    SILENCE_LIMIT,
    SWEEP_BATCH,
    AuditAction,
    EndReason,
    LiveViewMessage,
)
from src.live_view.exceptions import LiveViewConflictError
from src.live_view.models import InterviewViewing
from src.live_view.schemas import (
    LiveInterview,
    LiveInterviewList,
    LiveView,
    ViewingList,
    ViewingRead,
)
from src.livekit import client as livekit_client
from src.livekit.config import livekit_settings
from src.models import generate_id
from src.proctoring import service as proctoring_service
from src.proctoring.constants import OPEN_STATES
from src.proctoring.models import ProctoringSession
from src.voice_interviews.constants import RecordingMode, SessionStatus
from src.voice_interviews.models import InterviewInvitation, VoiceSession
from voice_agent.contract import names_in_discussion

logger = logging.getLogger(__name__)


def _get_identity(viewing_id: str) -> str:
    return f"viewer-{viewing_id}"


def _is_in_discussion(voice: VoiceSession) -> bool:
    """The agent decides it in the same way: its saved state has a part for it."""
    return bool(names_in_discussion(voice.plan)) and (
        voice.checkpoint is None or "discussion" in voice.checkpoint
    )


async def _list_open(
    session: AsyncSession, session_ids: Collection[str]
) -> list[tuple[InterviewViewing, str]]:
    rows = await session.execute(
        select(InterviewViewing, AppUser.name)
        .join(AppUser, AppUser.id == InterviewViewing.user_id)
        .where(
            InterviewViewing.session_id.in_(session_ids),
            InterviewViewing.ended_at.is_(None),
            InterviewViewing.deleted_at.is_(None),
        )
        .order_by(InterviewViewing.started_at)
    )
    return [(row[0], row[1]) for row in rows]


def _close(
    session: AsyncSession,
    viewing: InterviewViewing,
    application_id: str,
    reason: EndReason,
    *,
    actor: AppUser | None = None,
) -> None:
    viewing.ended_at = datetime.now(UTC)
    viewing.end_reason = reason
    viewing.mark_updated(actor.id if actor else None)
    record_event(
        session,
        action=AuditAction.ENDED,
        entity_type="application",
        entity_id=application_id,
        organisation_id=viewing.organisation_id,
        actor_id=actor.id if actor else None,
        actor_label=actor.name if actor else SYSTEM_ACTOR,
        after={
            "session_id": viewing.session_id,
            "viewing_id": viewing.id,
            "viewer_id": viewing.user_id,
            "reason": reason,
        },
    )


async def _remove(room: str, viewing_ids: Collection[str]) -> None:
    """A token only limits joining, so whoever may not watch any more is taken out."""
    for viewing_id in viewing_ids:
        try:
            await livekit_client.remove_participant(room, _get_identity(viewing_id))
        except AppError as exc:
            logger.warning("Viewer not removed: %s", type(exc).__name__)


async def list_live(session: AsyncSession, context: AuthContext) -> LiveInterviewList:
    """Live interviews this person may open."""
    query = (
        select(VoiceSession, Application.name, Job.title, ProctoringSession.id)
        .join(Application, Application.id == VoiceSession.application_id)
        .join(Job, Job.id == Application.job_id)
        .outerjoin(
            ProctoringSession,
            (ProctoringSession.session_id == VoiceSession.id)
            & ProctoringSession.status.in_(OPEN_STATES),
        )
        .where(
            VoiceSession.organisation_id == context.organisation_id,
            VoiceSession.status == SessionStatus.LIVE,
            VoiceSession.deleted_at.is_(None),
            Application.deleted_at.is_(None),
        )
        .order_by(VoiceSession.started_at)
    )
    if "candidates.read" not in context.permissions:
        query = query.where(
            exists().where(
                CampaignReviewer.campaign_id == Application.campaign_id,
                CampaignReviewer.user_id == context.user.id,
                CampaignReviewer.deleted_at.is_(None),
            )
        )
    rows = (await session.execute(query)).all()
    watchers: dict[str, list[str]] = defaultdict(list)
    limit = datetime.now(UTC) - SILENCE_LIMIT
    for viewing, name in await _list_open(session, [row[0].id for row in rows]):
        if viewing.last_seen_at > limit:
            watchers[viewing.session_id].append(name)
    return LiveInterviewList(
        items=[
            LiveInterview(
                session_id=voice.id,
                application_id=voice.application_id,
                candidate_name=name,
                job_title=title,
                started_at=voice.started_at,
                is_in_discussion=_is_in_discussion(voice),
                is_proctored=proctoring_id is not None,
                watched_by=watchers[voice.id],
            )
            for voice, name, title, proctoring_id in rows
        ]
    )


async def start(
    session: AsyncSession, context: AuthContext, session_id: str
) -> LiveView:
    """Take a place and return a token that can only watch. Commits."""
    if live_view_settings.LIVE_VIEW_MAX_VIEWERS == 0:
        raise LiveViewConflictError(LiveViewMessage.TURNED_OFF, "turned_off")
    livekit_client.check_configured()
    # Locked, so two people at the same moment cannot take the same place
    voice = await proctoring_service.get_interview(
        session, context, session_id, for_update=True
    )
    if voice.status != SessionStatus.LIVE:
        raise LiveViewConflictError(LiveViewMessage.NOT_LIVE, "not_live")
    consent = await session.scalar(
        select(InterviewInvitation.consent_version).where(
            InterviewInvitation.id == voice.invitation_id
        )
    )
    if (consent or 0) < MIN_CONSENT_VERSION:
        raise LiveViewConflictError(LiveViewMessage.NOT_AGREED, "not_agreed")
    now = datetime.now(UTC)
    others: list[str] = []
    removed: list[str] = []
    for viewing, name in await _list_open(session, [session_id]):
        if viewing.user_id == context.user.id:
            reason = EndReason.REPLACED
        elif viewing.last_seen_at < now - SILENCE_LIMIT:
            reason = EndReason.TIMED_OUT
        else:
            others.append(name)
            continue
        _close(session, viewing, voice.application_id, reason)
        removed.append(viewing.id)
    if len(others) >= live_view_settings.LIVE_VIEW_MAX_VIEWERS:
        raise LiveViewConflictError(
            LiveViewMessage.VIEWER_LIMIT.format(name=others[0]), "viewer_limit"
        )
    viewing = InterviewViewing(
        id=generate_id(),
        organisation_id=voice.organisation_id,
        session_id=session_id,
        user_id=context.user.id,
        started_at=now,
        last_seen_at=now,
    )
    viewing.mark_created(context.user.id)
    session.add(viewing)
    record_event(
        session,
        action=AuditAction.STARTED,
        entity_type="application",
        entity_id=voice.application_id,
        organisation_id=voice.organisation_id,
        actor_id=context.user.id,
        actor_label=context.user.name,
        after={"session_id": session_id, "viewing_id": viewing.id},
    )
    is_proctored = await session.scalar(
        select(ProctoringSession.id).where(
            ProctoringSession.session_id == session_id,
            ProctoringSession.status.in_(OPEN_STATES),
        )
    )
    ends_at = await session.scalar(
        select(Attempt.deadline_at).where(Attempt.id == voice.attempt_id)
    )
    if ends_at is None:
        raise NotFoundError
    room = voice.room
    view = LiveView(
        viewing_id=viewing.id,
        url=livekit_settings.LIVEKIT_URL,
        token=livekit_client.create_viewer_token(room, _get_identity(viewing.id)),
        confirm_every_seconds=CONFIRM_SECONDS,
        has_camera=voice.recording_mode == RecordingMode.VIDEO
        or is_proctored is not None,
        is_in_discussion=_is_in_discussion(voice),
        started_at=voice.started_at,
        ends_at=ends_at,
    )
    await session.commit()
    await _remove(room, removed)
    return view


async def _lock_own(
    session: AsyncSession, context: AuthContext, session_id: str, viewing_id: str
) -> InterviewViewing:
    viewing = await session.scalar(
        select(InterviewViewing)
        .where(
            InterviewViewing.id == viewing_id,
            InterviewViewing.session_id == session_id,
            InterviewViewing.user_id == context.user.id,
            InterviewViewing.organisation_id == context.organisation_id,
            InterviewViewing.deleted_at.is_(None),
        )
        .with_for_update()
    )
    if viewing is None:
        raise NotFoundError
    return viewing


async def confirm(
    session: AsyncSession, context: AuthContext, session_id: str, viewing_id: str
) -> None:
    """The person still watches. Their rights are checked again each time. Commits."""
    viewing = await _lock_own(session, context, session_id, viewing_id)
    if viewing.ended_at is not None:
        raise LiveViewConflictError(
            LiveViewMessage.VIEWING_ENDED, viewing.end_reason or EndReason.LEFT
        )
    voice = await session.get(VoiceSession, session_id)
    if voice is None:
        raise NotFoundError
    reason: EndReason | None = None
    if voice.status != SessionStatus.LIVE:
        reason = EndReason.INTERVIEW_ENDED
    else:
        try:
            await proctoring_service.get_interview(session, context, session_id)
        except NotFoundError:
            reason = EndReason.NO_PERMISSION
    if reason is None:
        viewing.last_seen_at = datetime.now(UTC)
        viewing.mark_updated(context.user.id)
        return await session.commit()
    room = voice.room
    _close(session, viewing, voice.application_id, reason)
    await session.commit()
    await _remove(room, [viewing_id])
    raise LiveViewConflictError(LiveViewMessage.VIEWING_ENDED, reason)


async def end(
    session: AsyncSession, context: AuthContext, session_id: str, viewing_id: str
) -> None:
    """The person leaves. Safe to repeat. Commits."""
    viewing = await _lock_own(session, context, session_id, viewing_id)
    if viewing.ended_at is not None:
        return
    voice = await session.get(VoiceSession, session_id)
    if voice is None:
        raise NotFoundError
    room = voice.room
    _close(session, viewing, voice.application_id, EndReason.LEFT, actor=context.user)
    await session.commit()
    await _remove(room, [viewing_id])


async def end_all(session: AsyncSession, session_id: str) -> None:
    """The interview is over. LiveKit closes the room, so nobody has to be removed.

    The caller commits.
    """
    viewings = await _list_open(session, [session_id])
    if not viewings:
        return
    application_id = await session.scalar(
        select(VoiceSession.application_id).where(VoiceSession.id == session_id)
    )
    for viewing, _ in viewings:
        _close(session, viewing, application_id or "", EndReason.INTERVIEW_ENDED)


async def end_silent(session: AsyncSession) -> None:
    """End viewings whose page was closed or lost its rights. Commits."""
    rows = (
        await session.execute(
            select(InterviewViewing, VoiceSession.application_id, VoiceSession.room)
            .join(VoiceSession, VoiceSession.id == InterviewViewing.session_id)
            .where(
                InterviewViewing.ended_at.is_(None),
                InterviewViewing.last_seen_at < datetime.now(UTC) - SILENCE_LIMIT,
                InterviewViewing.deleted_at.is_(None),
            )
            .limit(SWEEP_BATCH)
            .with_for_update(of=InterviewViewing, skip_locked=True)
        )
    ).all()
    leaving = [(room, viewing.id) for viewing, _, room in rows]
    for viewing, application_id, _ in rows:
        _close(session, viewing, application_id, EndReason.TIMED_OUT)
    await session.commit()
    await asyncio.gather(*(_remove(room, [id_]) for room, id_ in leaving))


async def list_viewings(
    session: AsyncSession, context: AuthContext, session_id: str
) -> ViewingList:
    """Who watched this interview, for the admins of the organisation."""
    await proctoring_service.get_interview(session, context, session_id)
    rows = await session.execute(
        select(InterviewViewing, AppUser.name)
        .join(AppUser, AppUser.id == InterviewViewing.user_id)
        .where(
            InterviewViewing.session_id == session_id,
            InterviewViewing.deleted_at.is_(None),
        )
        .order_by(InterviewViewing.started_at)
    )
    return ViewingList(
        items=[
            ViewingRead(
                id=viewing.id,
                user_name=name,
                started_at=viewing.started_at,
                ended_at=viewing.ended_at,
                end_reason=EndReason(viewing.end_reason)
                if viewing.end_reason
                else None,
            )
            for viewing, name in rows
        ]
    )
