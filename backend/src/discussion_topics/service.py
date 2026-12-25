from datetime import UTC, datetime
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.audit import service as audit_service
from src.auth.models import AppUser
from src.discussion_topics.constants import AuditAction, Level, WorkField
from src.discussion_topics.exceptions import TitleInUseError
from src.discussion_topics.models import DiscussionTopic
from src.discussion_topics.schemas import TopicCreate, TopicRead, TopicUpdate
from src.exceptions import NotFoundError
from src.models import generate_id
from src.pagination import PaginationParams, fetch_page


async def _save(session: AsyncSession) -> None:
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise TitleInUseError from exc


def _record(
    session: AsyncSession,
    actor: AppUser,
    topic: DiscussionTopic,
    action: AuditAction,
    *,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
) -> None:
    audit_service.record_event(
        session,
        action=action,
        entity_type=DiscussionTopic.__tablename__,
        entity_id=topic.id,
        organisation_id=None,
        actor_id=actor.id,
        actor_label=actor.name,
        before=before,
        after=after,
    )


async def _lock(session: AsyncSession, topic_id: str) -> DiscussionTopic:
    topic = await session.scalar(
        select(DiscussionTopic)
        .where(DiscussionTopic.id == topic_id, DiscussionTopic.deleted_at.is_(None))
        .with_for_update()
    )
    if topic is None:
        raise NotFoundError
    return topic


async def list_topics(
    session: AsyncSession,
    *,
    field: WorkField | None,
    level: Level | None,
    search: str | None,
    page: PaginationParams,
) -> tuple[list[TopicRead], int]:
    query = (
        select(DiscussionTopic)
        .where(DiscussionTopic.deleted_at.is_(None))
        .order_by(DiscussionTopic.created_at.desc(), DiscussionTopic.id)
    )
    if field is not None:
        query = query.where(DiscussionTopic.field == field)
    if level is not None:
        query = query.where(DiscussionTopic.level == level)
    if search:
        query = query.where(
            or_(
                DiscussionTopic.title.icontains(search, autoescape=True),
                DiscussionTopic.description.icontains(search, autoescape=True),
            )
        )
    rows, total = await fetch_page(session, query, page)
    return [TopicRead.model_validate(topic) for (topic,) in rows], total


async def create_topic(
    session: AsyncSession, actor: AppUser, data: TopicCreate
) -> TopicRead:
    topic = DiscussionTopic(
        id=generate_id(), created_at=datetime.now(UTC), **data.model_dump()
    )
    topic.mark_created(actor.id)
    session.add(topic)
    _record(
        session, actor, topic, AuditAction.CREATED, after=data.model_dump(mode="json")
    )
    await _save(session)
    return TopicRead.model_validate(topic)


async def update_topic(
    session: AsyncSession, actor: AppUser, topic_id: str, data: TopicUpdate
) -> TopicRead:
    topic = await _lock(session, topic_id)
    changes = data.model_dump(mode="json", exclude_unset=True)
    if changes:
        before = {name: getattr(topic, name) for name in changes}
        for name, value in changes.items():
            setattr(topic, name, value)
        topic.mark_updated(actor.id)
        _record(
            session, actor, topic, AuditAction.UPDATED, before=before, after=changes
        )
        await _save(session)
    return TopicRead.model_validate(topic)


async def delete_topic(session: AsyncSession, actor: AppUser, topic_id: str) -> None:
    """Hide a topic. Discussions that used it can still show it."""
    topic = await _lock(session, topic_id)
    topic.mark_deleted(actor.id)
    _record(session, actor, topic, AuditAction.DELETED, before={"title": topic.title})
    await session.commit()
