from decimal import Decimal
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.models import ID_LENGTH, AuditedBase


class Report(AuditedBase):
    __tablename__ = "report"
    __table_args__ = (
        ForeignKeyConstraint(
            ["application_id", "organisation_id"],
            ["application.id", "application.organisation_id"],
            name="fk_report_application_same_organisation",
        ),
        CheckConstraint(
            "overall_score BETWEEN 0 AND 100", name="ck_report_overall_score_range"
        ),
        CheckConstraint(
            "status IN ('creating', 'ready', 'failed')", name="ck_report_status_allowed"
        ),
        CheckConstraint(
            "source IN ('ai', 'manual', '')", name="ck_report_source_allowed"
        ),
        CheckConstraint(
            "basis IN ('interview', 'all_rounds')", name="ck_report_basis_allowed"
        ),
        Index(
            "uq_report_application_id_version",
            "application_id",
            "version",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        {"comment": "Result for one candidate, by version"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        index=True,
        comment="Owner organisation",
    )
    application_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("application.id"),
        index=True,
        comment="The candidate's application",
    )
    version: Mapped[int] = mapped_column(Integer, comment="Goes up for each new report")
    status: Mapped[str] = mapped_column(
        String(20),
        server_default=text("'creating'"),
        comment="creating / ready / failed",
    )
    summary: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="Short summary"
    )
    strengths: Mapped[Any] = mapped_column(
        JSONB, server_default=text("'[]'::jsonb"), comment="Strengths"
    )
    gaps: Mapped[Any] = mapped_column(
        JSONB, server_default=text("'[]'::jsonb"), comment="Gaps"
    )
    source: Mapped[str] = mapped_column(
        String(20),
        server_default=text("''"),
        comment="ai / manual (blank while creating)",
    )
    model: Mapped[str] = mapped_column(
        String(200), server_default=text("''"), comment="AI model used"
    )
    prompt_version: Mapped[str] = mapped_column(
        String(20), server_default=text("''"), comment="Version of the AI instructions"
    )
    basis: Mapped[str] = mapped_column(
        String(20),
        server_default=text("'all_rounds'"),
        comment="interview / all_rounds",
    )
    rubric_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("rubric.id"),
        index=True,
        comment="Exact criteria used",
    )
    overall_score: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 2),
        comment="0 to 100, calculated from the round weights; empty until every round is scored",
    )
    round_scores: Mapped[Any] = mapped_column(
        JSONB,
        server_default=text("'[]'::jsonb"),
        comment="Copy of each round: score, weight and status",
    )
    hints_used: Mapped[int] = mapped_column(
        Integer,
        server_default=text("0"),
        comment="Number of hints given in the interview",
    )


class ReportSkillScore(AuditedBase):
    __tablename__ = "report_skill_score"
    __table_args__ = (
        CheckConstraint(
            "level BETWEEN 0 AND max_level", name="ck_report_skill_score_level_range"
        ),
        CheckConstraint(
            "btrim(reason) <> ''", name="ck_report_skill_score_reason_not_blank"
        ),
        Index(
            "uq_report_skill_score_report_id_criterion_id",
            "report_id",
            "criterion_id",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        {"comment": "Score for one skill"},
    )

    report_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("report.id"), index=True, comment="The report"
    )
    criterion_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("rubric_criterion.id"),
        index=True,
        comment="The scoring criterion",
    )
    level: Mapped[int | None] = mapped_column(
        Integer, comment="Score; empty if there was not enough evidence"
    )
    max_level: Mapped[int] = mapped_column(
        Integer, server_default=text("5"), comment="Highest possible level"
    )
    original_level: Mapped[int | None] = mapped_column(
        Integer, comment="AI level before a person changed it (Phase 2)"
    )
    changed_by: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("app_user.id"),
        index=True,
        comment="Who changed it (Phase 2)",
    )
    reason: Mapped[str] = mapped_column(
        Text, comment="Why this level was given; cannot be blank"
    )
    change_reason: Mapped[str | None] = mapped_column(
        Text, comment="Why a person changed the level (Phase 2)"
    )


class ReportEvidence(AuditedBase):
    __tablename__ = "report_evidence"
    __table_args__ = (
        CheckConstraint(
            "source_type IN ('interview_turn', 'answer', 'gd_turn')",
            name="ck_report_evidence_source_type_allowed",
        ),
        {"comment": "Quotes that support a score"},
    )

    skill_score_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("report_skill_score.id"),
        index=True,
        comment="The skill score",
    )
    source_type: Mapped[str] = mapped_column(
        String(20), comment="interview_turn / answer / gd_turn"
    )
    source_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), comment="ID of the turn or answer; checked by the backend"
    )
    quote: Mapped[str] = mapped_column(
        Text, comment="Exact words; must exist in the source"
    )


class Decision(AuditedBase):
    __tablename__ = "decision"
    __table_args__ = (
        ForeignKeyConstraint(
            ["application_id", "organisation_id"],
            ["application.id", "application.organisation_id"],
            name="fk_decision_application_same_organisation",
        ),
        CheckConstraint("btrim(reason) <> ''", name="ck_decision_reason_not_blank"),
        CheckConstraint(
            "outcome IN ('shortlisted', 'on_hold', 'rejected')",
            name="ck_decision_outcome_allowed",
        ),
        CheckConstraint(
            "from_stage IN ('added', 'invited', 'in_progress', 'completed', 'shortlisted', 'on_hold', 'rejected')",
            name="ck_decision_from_stage_allowed",
        ),
        CheckConstraint(
            "to_stage IN ('added', 'invited', 'in_progress', 'completed', 'shortlisted', 'on_hold', 'rejected')",
            name="ck_decision_to_stage_allowed",
        ),
        {"comment": "Final choice, made by a person"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        index=True,
        comment="Owner organisation",
    )
    application_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("application.id"),
        index=True,
        comment="The candidate's application",
    )
    actor_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("app_user.id"), index=True, comment="Who did it"
    )
    outcome: Mapped[str] = mapped_column(
        String(20), comment="shortlisted / on_hold / rejected"
    )
    reason: Mapped[str] = mapped_column(
        Text, comment="Note from the person; cannot be blank"
    )
    from_stage: Mapped[str] = mapped_column(
        String(20),
        comment="added / invited / in_progress / completed / shortlisted / on_hold / rejected",
    )
    to_stage: Mapped[str] = mapped_column(
        String(20),
        comment="added / invited / in_progress / completed / shortlisted / on_hold / rejected",
    )
    unreviewed_events: Mapped[int] = mapped_column(
        Integer,
        server_default=text("0"),
        comment="Proctoring flags not yet reviewed (Phase 2)",
    )
    report_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("report.id"),
        index=True,
        comment="Report the person was looking at",
    )
