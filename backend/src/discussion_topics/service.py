from datetime import UTC, datetime
from typing import Any

from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.audit import service as audit_service
from src.auth.models import AppUser
from src.discussion_topics.constants import (
    AuditAction,
    Level,
    TopicOwner,
    WorkField,
)
from src.discussion_topics.exceptions import TitleInUseError
from src.discussion_topics.models import DiscussionTopic
from src.discussion_topics.schemas import (
    AvailableTopic,
    TopicCreate,
    TopicRead,
    TopicUpdate,
)
from src.exceptions import NotFoundError
from src.models import generate_id
from src.pagination import PaginationParams, fetch_page
from voice_agent.contract import TopicCategory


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
        organisation_id=topic.organisation_id,
        actor_id=actor.id,
        actor_label=actor.name,
        before=before,
        after=after,
    )


def _owned_by(organisation_id: str | None) -> ColumnElement[bool]:
    if organisation_id is None:
        return DiscussionTopic.organisation_id.is_(None)
    return DiscussionTopic.organisation_id == organisation_id


async def _lock(
    session: AsyncSession, topic_id: str, organisation_id: str | None
) -> DiscussionTopic:
    """Only topics of this owner. Others look like they do not exist."""
    topic = await session.scalar(
        select(DiscussionTopic)
        .where(
            DiscussionTopic.id == topic_id,
            DiscussionTopic.deleted_at.is_(None),
            _owned_by(organisation_id),
        )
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
        # Topics of an organisation are private to it
        .where(DiscussionTopic.deleted_at.is_(None), _owned_by(None))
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


def _describe(topic: DiscussionTopic) -> AvailableTopic:
    owner = TopicOwner.VERVIQ if topic.organisation_id is None else TopicOwner.OWN
    values = TopicRead.model_validate(topic).model_dump()
    return AvailableTopic(**values, owner=owner)


async def list_available(
    session: AsyncSession,
    organisation_id: str,
    *,
    owner: TopicOwner | None,
    category: TopicCategory | None,
    field: WorkField | None = None,
    level: Level | None = None,
    search: str | None,
    page: PaginationParams,
) -> tuple[list[AvailableTopic], int]:
    """The organisation's own topics first, then those of Verviq."""
    usable = or_(_owned_by(None), _owned_by(organisation_id))
    if owner is not None:
        usable = _owned_by(None if owner is TopicOwner.VERVIQ else organisation_id)
    query = (
        select(DiscussionTopic)
        .where(DiscussionTopic.deleted_at.is_(None), usable)
        .order_by(
            DiscussionTopic.organisation_id.is_(None),
            func.lower(DiscussionTopic.title),
            DiscussionTopic.id,
        )
    )
    if category is not None:
        query = query.where(DiscussionTopic.category == category)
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
    return [_describe(topic) for (topic,) in rows], total


async def find_topic(
    session: AsyncSession, organisation_id: str, topic_id: str
) -> DiscussionTopic | None:
    """A topic that this organisation may use."""
    return await session.scalar(
        select(DiscussionTopic).where(
            DiscussionTopic.id == topic_id,
            DiscussionTopic.deleted_at.is_(None),
            or_(_owned_by(None), _owned_by(organisation_id)),
        )
    )


async def create_topic(
    session: AsyncSession,
    actor: AppUser,
    data: TopicCreate,
    *,
    organisation_id: str | None = None,
) -> AvailableTopic:
    topic = DiscussionTopic(
        id=generate_id(),
        created_at=datetime.now(UTC),
        organisation_id=organisation_id,
        **data.model_dump(),
    )
    topic.mark_created(actor.id)
    session.add(topic)
    _record(
        session, actor, topic, AuditAction.CREATED, after=data.model_dump(mode="json")
    )
    await _save(session)
    return _describe(topic)


async def update_topic(
    session: AsyncSession,
    actor: AppUser,
    topic_id: str,
    data: TopicUpdate,
    *,
    organisation_id: str | None = None,
) -> AvailableTopic:
    topic = await _lock(session, topic_id, organisation_id)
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
    return _describe(topic)


async def delete_topic(
    session: AsyncSession,
    actor: AppUser,
    topic_id: str,
    *,
    organisation_id: str | None = None,
) -> None:
    """Hide a topic. Discussions that used it can still show it."""
    topic = await _lock(session, topic_id, organisation_id)
    topic.mark_deleted(actor.id)
    _record(session, actor, topic, AuditAction.DELETED, before={"title": topic.title})
    await session.commit()
