from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.models import ID_LENGTH, AuditedBase


class Plan(AuditedBase):
    __tablename__ = "plan"
    __table_args__ = (
        CheckConstraint(
            "price_minor >= 0 AND included_credits >= 0",
            name="ck_plan_price_minor_range",
        ),
        {"comment": "Plans created by the platform admin"},
    )

    code: Mapped[str] = mapped_column(
        String(40), unique=True, comment="Fixed short name"
    )
    name: Mapped[str] = mapped_column(String(120), comment="Name shown on screen")
    description: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="What the plan includes"
    )
    price_minor: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), comment="Price in paise: 100 = 1 rupee"
    )
    currency: Mapped[str] = mapped_column(
        String(3), server_default=text("'INR'"), comment="Currency code"
    )
    included_credits: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), comment="Credits given with the plan"
    )
    limits: Mapped[dict[str, int]] = mapped_column(
        JSONB,
        server_default=text("'{}'::jsonb"),
        comment="Most an organisation can use in total, by key, such as interviews. "
        "A missing key means no limit",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, server_default=text("true"), comment="Can be assigned"
    )


class OrganisationPlan(AuditedBase):
    __tablename__ = "organisation_plan"
    __table_args__ = (
        CheckConstraint(
            "status IN ('active', 'expired', 'cancelled')",
            name="ck_organisation_plan_status_allowed",
        ),
        Index(
            "uq_organisation_plan_organisation_id",
            "organisation_id",
            unique=True,
            postgresql_where=text("deleted_at IS NULL AND status = 'active'"),
        ),
        {"comment": "Which plan an organisation is on"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        index=True,
        comment="Owner organisation",
    )
    plan_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("plan.id"), index=True, comment="The plan"
    )
    status: Mapped[str] = mapped_column(
        String(20),
        server_default=text("'active'"),
        comment="active / expired / cancelled",
    )
    starts_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()"), comment="Start"
    )
    ends_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="End; empty means no end date"
    )
