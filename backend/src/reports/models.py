from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.models import ID_LENGTH, AuditedBase


class Recommendation(AuditedBase):
    """What AI suggests to the recruiter. It never moves anyone.

    What a person decided is in `decision`, with their name and the time.
    """

    __tablename__ = "recommendation"
    __table_args__ = (
        CheckConstraint(
            "label IN ('recommend_advance', 'review_further', 'not_recommended')",
            name="ck_recommendation_label_allowed",
        ),
        CheckConstraint(
            "confidence IN ('low', 'medium', 'high')",
            name="ck_recommendation_confidence_allowed",
        ),
        # A new one replaces the old one, which stays for the history
        Index(
            "uq_recommendation_application_id",
            "application_id",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        {"comment": "AI's suggestion for each application. A person decides"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        index=True,
        comment="Owner organisation",
    )
    application_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("application.id"), comment="Candidate and job"
    )
    label: Mapped[str] = mapped_column(
        String(30), comment="recommend_advance / review_further / not_recommended"
    )
    confidence: Mapped[str] = mapped_column(String(10), comment="low / medium / high")
    summary: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="One or two sentences"
    )
    headline: Mapped[str] = mapped_column(
        Text,
        server_default=text("''"),
        comment="Title of the report, about the skills. Can be empty",
    )
    next_questions: Mapped[list[str]] = mapped_column(
        JSONB,
        server_default=text("'[]'::jsonb"),
        comment="What a person could ask next",
    )
    reasons: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB,
        server_default=text("'[]'::jsonb"),
        comment="[{kind, text, attempt_id, question_id, turn_id, criterion}], "
        "one answer each",
    )
    skill_ids_not_covered: Mapped[list[str]] = mapped_column(
        JSONB, server_default=text("'[]'::jsonb"), comment="Skills without any answer"
    )
    based_on_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), comment="When the marks were read. Later ones are new"
    )
    is_simulated: Mapped[bool] = mapped_column(
        server_default=text("false"), comment="Made from the scores, without AI"
    )
