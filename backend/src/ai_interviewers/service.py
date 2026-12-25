from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.ai_interviewers.constants import AuditAction
from src.ai_interviewers.exceptions import NothingToPublishError
from src.ai_interviewers.models import AiInterviewer
from src.ai_interviewers.schemas import (
    InterviewerDetails,
    InterviewerRead,
    InterviewerUpdate,
)
from src.audit import service as audit_service
from src.auth.models import AppUser
from src.exceptions import NotFoundError
from src.models import generate_id


def _draft(interviewer: AiInterviewer) -> dict[str, Any]:
    return InterviewerDetails.model_validate(interviewer).model_dump(mode="json")


def _read(interviewer: AiInterviewer) -> InterviewerRead:
    draft = _draft(interviewer)
    return InterviewerRead(
        id=interviewer.id,
        draft=InterviewerDetails(**draft),
        published=(
            InterviewerDetails(**interviewer.published)
            if interviewer.published
            else None
        ),
        has_changes=draft != interviewer.published,
        version=interviewer.version,
        published_at=interviewer.published_at,
        updated_at=interviewer.updated_at,
    )


def _record(
    session: AsyncSession,
    actor: AppUser,
    interviewer: AiInterviewer,
    action: AuditAction,
    *,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
) -> None:
    audit_service.record_event(
        session,
        action=action,
        entity_type=AiInterviewer.__tablename__,
        entity_id=interviewer.id,
        organisation_id=None,
        actor_id=actor.id,
        actor_label=actor.name,
        before=before,
        after=after,
    )


def _touch(interviewer: AiInterviewer, actor: AppUser) -> None:
    # Set here and not by the database, so it can be returned without another query
    interviewer.updated_at = datetime.now(UTC)
    interviewer.mark_updated(actor.id)


async def _lock(session: AsyncSession, interviewer_id: str) -> AiInterviewer:
    interviewer = await session.scalar(
        select(AiInterviewer)
        .where(AiInterviewer.id == interviewer_id, AiInterviewer.deleted_at.is_(None))
        .with_for_update()
    )
    if interviewer is None:
        raise NotFoundError
    return interviewer


async def list_interviewers(session: AsyncSession) -> list[InterviewerRead]:
    rows = await session.scalars(
        select(AiInterviewer)
        .where(AiInterviewer.deleted_at.is_(None))
        .order_by(AiInterviewer.created_at, AiInterviewer.id)
    )
    return [_read(interviewer) for interviewer in rows]


async def create_interviewer(
    session: AsyncSession, actor: AppUser, data: InterviewerDetails
) -> InterviewerRead:
    interviewer = AiInterviewer(
        id=generate_id(), version=0, updated_at=datetime.now(UTC), **data.model_dump()
    )
    interviewer.mark_created(actor.id)
    session.add(interviewer)
    _record(
        session,
        actor,
        interviewer,
        AuditAction.CREATED,
        after=data.model_dump(mode="json"),
    )
    await session.commit()
    return _read(interviewer)


async def update_interviewer(
    session: AsyncSession, actor: AppUser, interviewer_id: str, data: InterviewerUpdate
) -> InterviewerRead:
    interviewer = await _lock(session, interviewer_id)
    changes = data.model_dump(mode="json", exclude_unset=True)
    if changes:
        draft = _draft(interviewer)
        for name, value in changes.items():
            setattr(interviewer, name, value)
        _touch(interviewer, actor)
        _record(
            session,
            actor,
            interviewer,
            AuditAction.UPDATED,
            before={name: draft[name] for name in changes},
            after=changes,
        )
        await session.commit()
    return _read(interviewer)


async def publish_interviewer(
    session: AsyncSession, actor: AppUser, interviewer_id: str
) -> InterviewerRead:
    interviewer = await _lock(session, interviewer_id)
    draft = _draft(interviewer)
    if draft == interviewer.published:
        raise NothingToPublishError
    before = interviewer.published
    interviewer.published = draft
    interviewer.version += 1
    interviewer.published_at = datetime.now(UTC)
    _touch(interviewer, actor)
    _record(
        session, actor, interviewer, AuditAction.PUBLISHED, before=before, after=draft
    )
    await session.commit()
    return _read(interviewer)


async def delete_interviewer(
    session: AsyncSession, actor: AppUser, interviewer_id: str
) -> None:
    interviewer = await _lock(session, interviewer_id)
    interviewer.mark_deleted(actor.id)
    _record(
        session, actor, interviewer, AuditAction.DELETED, before=_draft(interviewer)
    )
    await session.commit()
