from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.models import ID_LENGTH, AuditedBase


def _json_list(comment: str) -> Mapped[list[Any]]:
    return mapped_column(JSONB, server_default=text("'[]'::jsonb"), comment=comment)


class DiscussionRubric(AuditedBase):
    """What is assessed. A change is a new version, so old scores stay explainable."""

    __tablename__ = "gd_rubric"
    __table_args__ = (
        CheckConstraint("version > 0", name="ck_gd_rubric_version"),
        {"comment": "Versions of the rubric for group discussions"},
    )

    version: Mapped[int] = mapped_column(
        Integer, unique=True, comment="The highest one is used"
    )
    competencies: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, comment="[{code, name, description, weight, anchors: {1, 3, 5}}]"
    )
    not_scored: Mapped[list[str]] = mapped_column(
        JSONB, comment="What must never change a score"
    )


class DiscussionEvaluation(AuditedBase):
    """One version of the score of one discussion. A person makes the decision."""

    __tablename__ = "gd_evaluation"
    __table_args__ = (
        CheckConstraint(
            "status IN ('processing', 'ready', 'insufficient_evidence', 'failed')",
            name="ck_gd_evaluation_status_allowed",
        ),
        CheckConstraint(
            "band IN ('strong', 'good', 'developing', 'needs_improvement')",
            name="ck_gd_evaluation_band_allowed",
        ),
        CheckConstraint(
            "confidence IN ('high', 'medium', 'low')",
            name="ck_gd_evaluation_confidence_allowed",
        ),
        CheckConstraint("overall BETWEEN 1 AND 5", name="ck_gd_evaluation_overall"),
        CheckConstraint(
            "round_weight BETWEEN 0 AND 50", name="ck_gd_evaluation_round_weight"
        ),
        UniqueConstraint("session_id", "version", name="uq_gd_evaluation_version"),
        Index(
            "uq_gd_evaluation_session_id_current",
            "session_id",
            unique=True,
            postgresql_where=text("is_current AND deleted_at IS NULL"),
        ),
        {"comment": "Scores of group discussions, all versions"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        index=True,
        comment="Whose it is",
    )
    session_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("voice_session.id"), comment="Interview"
    )
    rubric_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("gd_rubric.id"), index=True, comment="Rubric"
    )
    version: Mapped[int] = mapped_column(Integer, comment="1 for the first score")
    is_current: Mapped[bool] = mapped_column(
        Boolean, server_default=text("true"), comment="The version that is shown"
    )
    status: Mapped[str] = mapped_column(
        String(30),
        server_default=text("'processing'"),
        comment="processing / ready / insufficient_evidence / failed",
    )
    weights: Mapped[dict[str, int]] = mapped_column(
        JSONB, comment="Percent of each competency, copied from the invitation"
    )
    round_weight: Mapped[int] = mapped_column(
        Integer, comment="Percent of the score of the interview round"
    )
    model: Mapped[str] = mapped_column(
        String(100), server_default=text("''"), comment="AI model that assessed it"
    )
    prompt_version: Mapped[str] = mapped_column(
        String(20), comment="Version of the instructions"
    )
    overall: Mapped[Decimal | None] = mapped_column(
        Numeric(2, 1), comment="1 to 5, with the changes of people"
    )
    band: Mapped[str | None] = mapped_column(
        String(20), comment="strong / good / developing / needs_improvement"
    )
    confidence: Mapped[str | None] = mapped_column(
        String(10), comment="high / medium / low"
    )
    coverage: Mapped[list[str]] = _json_list("Codes of what limits the score")
    flags: Mapped[list[str]] = _json_list("Codes of what a person should look at")
    strengths: Mapped[list[str]] = _json_list("At most 3")
    improvements: Mapped[list[str]] = _json_list("At most 3")
    notable_moments: Mapped[list[dict[str, Any]]] = _json_list(
        "[{line_id, title, why}]"
    )
    passes: Mapped[list[dict[str, Any]]] = _json_list(
        "Checked answers of the AI, so that a new try does not pay again"
    )
    is_counted: Mapped[bool] = mapped_column(
        Boolean,
        server_default=text("true"),
        comment="False: a person took it out of the score of the round",
    )
    counting_reason: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="Why a person changed that"
    )


def _evaluation_id() -> Mapped[str]:
    return mapped_column(
        String(ID_LENGTH), ForeignKey("gd_evaluation.id"), comment="Score it is part of"
    )


class CompetencyScore(AuditedBase):
    __tablename__ = "gd_competency_score"
    __table_args__ = (
        CheckConstraint(
            "score BETWEEN 1 AND 5 AND override_score BETWEEN 1 AND 5",
            name="ck_gd_competency_score_range",
        ),
        CheckConstraint(
            "confidence IN ('high', 'medium', 'low')",
            name="ck_gd_competency_score_confidence_allowed",
        ),
        CheckConstraint(
            "override_score IS NULL OR override_reason <> ''",
            name="ck_gd_competency_score_override_reason",
        ),
        UniqueConstraint(
            "evaluation_id", "competency", name="uq_gd_competency_score_competency"
        ),
        {"comment": "Score of each competency, with its evidence"},
    )

    evaluation_id: Mapped[str] = _evaluation_id()
    competency: Mapped[str] = mapped_column(String(20), comment="Code in the rubric")
    weight: Mapped[int] = mapped_column(Integer, comment="Percent of the overall score")
    ai_scores: Mapped[list[int]] = _json_list("1 to 5 from each pass of the AI")
    ai_score: Mapped[Decimal] = mapped_column(
        Numeric(2, 1), comment="Average of two passes, or the middle of three"
    )
    metric_score: Mapped[Decimal | None] = mapped_column(
        Numeric(2, 1), comment="From measured facts. Empty: none for this one"
    )
    score: Mapped[Decimal] = mapped_column(
        Numeric(2, 1), comment="Both together. Never changed afterwards"
    )
    anchor: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="Behaviour of the rubric it matched"
    )
    confidence: Mapped[str] = mapped_column(String(10), comment="high / medium / low")
    needs_review: Mapped[bool] = mapped_column(
        Boolean, server_default=text("false"), comment="A person should check it"
    )
    evidence: Mapped[list[dict[str, Any]]] = _json_list("[{line_id, quote, why}]")
    rationale: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="At most two sentences"
    )
    override_score: Mapped[Decimal | None] = mapped_column(
        Numeric(2, 1), comment="Score a person gave instead"
    )
    override_reason: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="Why they changed it"
    )
    overridden_by: Mapped[str | None] = mapped_column(
        String(ID_LENGTH), ForeignKey("app_user.id"), comment="Who changed it"
    )
    overridden_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When they changed it"
    )


class DiscussionMetric(AuditedBase):
    """One measured fact about the candidate. Others are only shown, never scored."""

    __tablename__ = "gd_metric"
    __table_args__ = (
        CheckConstraint("score BETWEEN 1 AND 5", name="ck_gd_metric_score"),
        UniqueConstraint("evaluation_id", "name", name="uq_gd_metric_name"),
        {"comment": "Measured facts of group discussions"},
    )

    evaluation_id: Mapped[str] = _evaluation_id()
    name: Mapped[str] = mapped_column(String(40), comment="Code of the fact")
    value: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2), comment="Empty: could not be measured"
    )
    unit: Mapped[str] = mapped_column(
        String(20), comment="count / seconds / percent / per_minute / words / yes_no"
    )
    opportunities: Mapped[int | None] = mapped_column(
        Integer, comment="How often it could have happened"
    )
    competency: Mapped[str | None] = mapped_column(
        String(20), comment="What it counts for. Empty: only shown"
    )
    score: Mapped[Decimal | None] = mapped_column(
        Numeric(2, 1), comment="1 to 5. Empty: not scored"
    )
