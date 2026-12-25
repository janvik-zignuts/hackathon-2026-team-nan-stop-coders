from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy import text as sql_text
from sqlalchemy.orm import Mapped, mapped_column

from src.models import ID_LENGTH, AuditedBase


class GdTopic(AuditedBase):
    __tablename__ = "gd_topic"
    __table_args__ = ({"comment": "Group discussion topic library"},)

    organisation_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        index=True,
        comment="Empty for platform topics",
    )
    title: Mapped[str] = mapped_column(String(200), comment="The topic")
    description: Mapped[str] = mapped_column(
        Text, server_default=sql_text("''"), comment="Background for the moderator"
    )
    field: Mapped[str] = mapped_column(
        String(40), server_default=sql_text("''"), comment="Blank fits any field"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        server_default=sql_text("true"),
        comment="Can be used in new discussions",
    )


class GroupDiscussion(AuditedBase):
    __tablename__ = "group_discussion"
    __table_args__ = (
        ForeignKeyConstraint(
            ["campaign_id", "organisation_id"],
            ["campaign.id", "campaign.organisation_id"],
            name="fk_group_discussion_campaign_same_organisation",
        ),
        ForeignKeyConstraint(
            ["round_id", "organisation_id"],
            ["campaign_round.id", "campaign_round.organisation_id"],
            name="fk_group_discussion_round_same_organisation",
        ),
        CheckConstraint(
            "status IN ('lobby', 'in_progress', 'completed', 'cancelled')",
            name="ck_group_discussion_status_allowed",
        ),
        CheckConstraint(
            "source IN ('library', 'ai')", name="ck_group_discussion_source_allowed"
        ),
        {"comment": "One discussion"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        index=True,
        comment="Owner organisation",
    )
    campaign_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("campaign.id"), index=True, comment="The job"
    )
    round_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("campaign_round.id"),
        index=True,
        comment="Group discussion round",
    )
    topic_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("gd_topic.id"),
        index=True,
        comment="Library topic; empty when AI wrote the topic",
    )
    topic: Mapped[str] = mapped_column(Text, comment="Copy of the topic used")
    status: Mapped[str] = mapped_column(
        String(20),
        server_default=sql_text("'lobby'"),
        comment="lobby / in_progress / completed / cancelled",
    )
    turn_limit: Mapped[int] = mapped_column(
        Integer, server_default=sql_text("12"), comment="Most turns in total"
    )
    source: Mapped[str] = mapped_column(
        String(20), server_default=sql_text("'library'"), comment="library / ai"
    )
    duration_minutes: Mapped[int] = mapped_column(
        Integer, server_default=sql_text("15"), comment="Total time"
    )
    turn_seconds: Mapped[int] = mapped_column(
        Integer, server_default=sql_text("60"), comment="Longest single turn"
    )
    current_participant_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey(
            "gd_participant.id",
            use_alter=True,
            name="fk_group_discussion_current_participant",
        ),
        index=True,
        comment="Who is speaking now; empty when it is the AI moderator",
    )
    turn_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When the current turn started"
    )
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When the discussion started"
    )
    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When the discussion ended"
    )


class GdParticipant(AuditedBase):
    __tablename__ = "gd_participant"
    __table_args__ = (
        Index(
            "uq_gd_participant_discussion_id_application_id",
            "discussion_id",
            "application_id",
            unique=True,
            postgresql_where=sql_text("deleted_at IS NULL"),
        ),
        {"comment": "Candidates in a discussion"},
    )

    discussion_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("group_discussion.id"),
        index=True,
        comment="The discussion",
    )
    application_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("application.id"),
        index=True,
        comment="The candidate's application",
    )
    name: Mapped[str] = mapped_column(String(200), comment="Name shown in the room")
    joined_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When they joined"
    )
    attempt_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("round_attempt.id"),
        unique=True,
        comment="Attempt that receives the round score; empty until they join",
    )
    position: Mapped[int] = mapped_column(
        Integer, server_default=sql_text("0"), comment="Speaking order"
    )
    left_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When they left early"
    )


class GdTurn(AuditedBase):
    __tablename__ = "gd_turn"
    __table_args__ = (
        Index(
            "uq_gd_turn_discussion_id_position",
            "discussion_id",
            "position",
            unique=True,
            postgresql_where=sql_text("deleted_at IS NULL"),
        ),
        Index(
            "uq_gd_turn_discussion_id_client_request_id",
            "discussion_id",
            "client_request_id",
            unique=True,
            postgresql_where=sql_text("deleted_at IS NULL"),
        ),
        {"comment": "Each thing said in the discussion"},
    )

    discussion_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("group_discussion.id"),
        index=True,
        comment="The discussion",
    )
    participant_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("gd_participant.id"),
        index=True,
        comment="Speaker; empty for the AI moderator",
    )
    position: Mapped[int] = mapped_column(Integer, comment="Order")
    text: Mapped[str] = mapped_column(Text, comment="What was said")
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When speaking started"
    )
    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When speaking ended"
    )
    client_request_id: Mapped[str | None] = mapped_column(
        String(40), comment="Stops the same turn being saved twice"
    )


class GdCriterionScore(AuditedBase):
    __tablename__ = "gd_criterion_score"
    __table_args__ = (
        CheckConstraint(
            "score BETWEEN 0 AND max_score", name="ck_gd_criterion_score_score_range"
        ),
        CheckConstraint(
            "btrim(reason) <> ''", name="ck_gd_criterion_score_reason_not_blank"
        ),
        CheckConstraint(
            "criterion IN ('communication', 'confidence', 'knowledge', 'logic', 'listening', 'leadership', 'teamwork', 'time_use')",
            name="ck_gd_criterion_score_criterion_allowed",
        ),
        Index(
            "uq_gd_criterion_score_participant_id_criterion",
            "participant_id",
            "criterion",
            unique=True,
            postgresql_where=sql_text("deleted_at IS NULL"),
        ),
        {"comment": "Eight scores for each participant"},
    )

    participant_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("gd_participant.id"),
        index=True,
        comment="Who is scored",
    )
    criterion: Mapped[str] = mapped_column(
        String(40), comment="One of the eight criteria"
    )
    score: Mapped[Decimal] = mapped_column(Numeric(5, 2), comment="Score given")
    max_score: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), server_default=sql_text("10"), comment="Highest possible score"
    )
    reason: Mapped[str] = mapped_column(Text, comment="Why this score was given")
    quote: Mapped[str] = mapped_column(
        Text, server_default=sql_text("''"), comment="Exact words from the transcript"
    )
    evidence_turn_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("gd_turn.id"),
        index=True,
        comment="Turn the quote comes from",
    )
