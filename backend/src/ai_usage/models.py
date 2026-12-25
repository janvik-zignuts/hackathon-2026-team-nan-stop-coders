from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Integer, Numeric, String, text
from sqlalchemy.orm import Mapped, mapped_column

from src.models import ID_LENGTH, AuditedBase


class AIUsageEvent(AuditedBase):
    __tablename__ = "ai_usage_event"
    __table_args__ = (
        CheckConstraint(
            "status IN ('success', 'failed')", name="ck_ai_usage_event_status_allowed"
        ),
        {"comment": "What each AI call used"},
    )

    organisation_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        index=True,
        comment="Owner organisation",
    )
    campaign_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH), ForeignKey("campaign.id"), index=True, comment="The job"
    )
    feature: Mapped[str] = mapped_column(String(40), comment="What the AI was used for")
    provider: Mapped[str] = mapped_column(String(40), comment="AI service")
    model: Mapped[str] = mapped_column(
        String(200), server_default=text("''"), comment="AI model used"
    )
    prompt_version: Mapped[str] = mapped_column(
        String(20), server_default=text("''"), comment="Version of the AI instructions"
    )
    input_units: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), comment="Tokens sent"
    )
    output_units: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), comment="Tokens received"
    )
    seconds: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), server_default=text("0"), comment="Audio length"
    )
    latency_ms: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), comment="How long the call took"
    )
    status: Mapped[str] = mapped_column(String(20), comment="success / failed")
