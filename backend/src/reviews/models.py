from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from src.models import ID_LENGTH, AuditedBase


class Rating(AuditedBase):
    """A teammate's own view of one skill, 1 to 5."""

    __tablename__ = "rating"
    __table_args__ = (
        CheckConstraint("value BETWEEN 1 AND 5", name="ck_rating_value"),
        Index(
            "uq_rating_application_id_user_id_skill_id",
            "application_id",
            "user_id",
            "skill_id",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        {"comment": "Ratings by teammates. Final once submitted"},
    )

    application_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("application.id"), comment="Whose"
    )
    user_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("app_user.id"), index=True, comment="Who rated"
    )
    skill_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("campaign_skill.id"), index=True, comment="Skill"
    )
    value: Mapped[int] = mapped_column(Integer, comment="1 to 5")
    note: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="Why this rating"
    )


class TeamNote(AuditedBase):
    """A note only the team can read."""

    __tablename__ = "team_note"
    __table_args__ = ({"comment": "Team notes about an application"},)

    application_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("application.id"), index=True, comment="About"
    )
    user_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("app_user.id"), index=True, comment="Author"
    )
    body: Mapped[str] = mapped_column(Text, comment="The note")


class StepLeftOut(AuditedBase):
    """A person removed one step for one candidate."""

    __tablename__ = "step_left_out"
    __table_args__ = (
        Index(
            "uq_step_left_out_application_id_step_id",
            "application_id",
            "step_id",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        {"comment": "Steps that do not count for one candidate"},
    )

    application_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("application.id"), comment="Whose"
    )
    step_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("campaign_step.id"), index=True, comment="Step"
    )
    user_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("app_user.id"), index=True, comment="Who did it"
    )
    reason: Mapped[str] = mapped_column(Text, comment="Why")


class Decision(AuditedBase):
    """A named person's decision. There is no decision without a person."""

    __tablename__ = "decision"
    __table_args__ = (
        CheckConstraint(
            "outcome IN ('move_forward', 'hold', 'end_hold', 'select', 'reject')",
            name="ck_decision_outcome_allowed",
        ),
        CheckConstraint(
            "outcome = 'end_hold' OR length(reason) >= 5", name="ck_decision_reason"
        ),
        {"comment": "Every decision about an application"},
    )

    application_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("application.id"), index=True, comment="About"
    )
    user_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("app_user.id"), index=True, comment="Who decided"
    )
    outcome: Mapped[str] = mapped_column(
        String(20), comment="move_forward / hold / end_hold / select / reject"
    )
    reason: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="Never shown to the candidate"
    )
    from_stage: Mapped[str] = mapped_column(String(20), comment="Stage before")
    to_stage: Mapped[str] = mapped_column(String(20), comment="Stage after")
    step_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("campaign_step.id"),
        index=True,
        comment="move_forward: the round it opened",
    )
    unchecked_warnings: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), comment="Open warnings at that moment"
    )
