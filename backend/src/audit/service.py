from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from src.audit.models import AuditEvent

SYSTEM_ACTOR = "system"


def record_event(
    session: AsyncSession,
    *,
    action: str,
    entity_type: str,
    entity_id: str,
    organisation_id: str | None,
    actor_id: str | None = None,
    actor_label: str = SYSTEM_ACTOR,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
) -> None:
    """Add an audit event to the caller's transaction, so both are saved or neither is.

    Never pass passwords, tokens or their hashes in `before` or `after`.
    """
    event = AuditEvent(
        organisation_id=organisation_id,
        actor_id=actor_id,
        actor_label=actor_label,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        before=before,
        after=after,
    )
    event.mark_created(actor_id)
    session.add(event)
