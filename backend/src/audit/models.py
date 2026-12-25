from typing import Any

from sqlalchemy import ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.models import ID_LENGTH, AuditedBase


class AuditEvent(AuditedBase):
    __tablename__ = "audit_event"
    __table_args__ = (
        Index(
            "ix_audit_event_organisation_id_created_at", "organisation_id", "created_at"
        ),
        {"comment": "Who changed what; rows are never edited"},
    )

    organisation_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        index=True,
        comment="Empty only for platform-level events",
    )
    actor_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("app_user.id"),
        index=True,
        comment="Empty for system actions and candidates; see actor_label",
    )
    actor_label: Mapped[str] = mapped_column(
        String(200), comment="Name at the time, or system / candidate"
    )
    action: Mapped[str] = mapped_column(
        String(200), comment="What happened, such as role.updated"
    )
    entity_type: Mapped[str] = mapped_column(String(40), comment="Table that changed")
    entity_id: Mapped[str] = mapped_column(String(200), comment="Record that changed")
    before: Mapped[Any | None] = mapped_column(JSONB, comment="Old values; no secrets")
    after: Mapped[Any | None] = mapped_column(JSONB, comment="New values; no secrets")
    request_id: Mapped[str | None] = mapped_column(
        String(64), comment="Same ID as in the error log"
    )
