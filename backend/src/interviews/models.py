from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy import text as sql_text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.models import ID_LENGTH, AuditedBase


class AIInterviewer(AuditedBase):
    __tablename__ = "ai_interviewer"
    __table_args__ = (
        CheckConstraint(
            "role_type IN ('hr', 'field', 'management')",
            name="ck_ai_interviewer_role_type_allowed",
        ),
        {"comment": "The AI interviewers admins can edit"},
    )

    organisation_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        index=True,
        comment="Empty for platform interviewers",
    )
    role_type: Mapped[str] = mapped_column(
        String(20), comment="hr / field / management"
    )
    field: Mapped[str] = mapped_column(
        String(40),
        server_default=sql_text("''"),
        comment="For the field expert; blank fits any field",
    )
    name: Mapped[str] = mapped_column(
        String(120), comment="Name shown to the candidate"
    )
    avatar_key: Mapped[str] = mapped_column(
        String(80), comment="Which built-in avatar to show"
    )
    voice: Mapped[str] = mapped_column(
        String(80), comment="Voice name from the voice service"
    )
    instructions: Mapped[str] = mapped_column(
        Text, comment="How the interviewer behaves"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        server_default=sql_text("true"),
        comment="Can be used in new interviews",
    )


class RoundInterviewer(AuditedBase):
    __tablename__ = "round_interviewer"
    __table_args__ = (
        Index(
            "uq_round_interviewer_round_id_position",
            "round_id",
            "position",
            unique=True,
            postgresql_where=sql_text("deleted_at IS NULL"),
        ),
        Index(
            "uq_round_interviewer_round_id_ai_interviewer_id",
            "round_id",
            "ai_interviewer_id",
            unique=True,
            postgresql_where=sql_text("deleted_at IS NULL"),
        ),
        {"comment": "The three interviewers for an interview round"},
    )

    round_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("campaign_round.id"),
        index=True,
        comment="Interview round",
    )
    ai_interviewer_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("ai_interviewer.id"),
        index=True,
        comment="The interviewer",
    )
    position: Mapped[int] = mapped_column(Integer, comment="Speaking order: 1, 2, 3")


class InterviewSession(AuditedBase):
    __tablename__ = "interview_session"
    __table_args__ = (
        ForeignKeyConstraint(
            ["application_id", "organisation_id"],
            ["application.id", "application.organisation_id"],
            name="fk_interview_session_application_same_organisation",
        ),
        CheckConstraint(
            "status IN ('in_progress', 'completed', 'failed', 'cancelled')",
            name="ck_interview_session_status_allowed",
        ),
        CheckConstraint(
            "state IN ('asking', 'listening', 'thinking', 'finished')",
            name="ck_interview_session_state_allowed",
        ),
        CheckConstraint(
            "current_agent IN ('hr', 'field', 'management')",
            name="ck_interview_session_current_agent_allowed",
        ),
        CheckConstraint(
            "mode IN ('voice', 'text')", name="ck_interview_session_mode_allowed"
        ),
        CheckConstraint(
            "room_mode IN ('one_screen', 'three_screens')",
            name="ck_interview_session_room_mode_allowed",
        ),
        {"comment": "One live AI interview"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        index=True,
        comment="Owner organisation",
    )
    attempt_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("round_attempt.id"),
        unique=True,
        comment="The attempt",
    )
    application_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("application.id"),
        index=True,
        comment="The candidate's application",
    )
    status: Mapped[str] = mapped_column(
        String(20),
        server_default=sql_text("'in_progress'"),
        comment="in_progress / completed / failed / cancelled",
    )
    state: Mapped[str] = mapped_column(
        String(20),
        server_default=sql_text("'asking'"),
        comment="asking / listening / thinking / finished",
    )
    state_since: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=sql_text("now()"),
        comment="When this state started",
    )
    current_agent: Mapped[str] = mapped_column(
        String(20), server_default=sql_text("'hr'"), comment="hr / field / management"
    )
    mode: Mapped[str] = mapped_column(
        String(20), server_default=sql_text("'voice'"), comment="voice / text"
    )
    mode_reason: Mapped[str] = mapped_column(
        String(200), server_default=sql_text("''"), comment="Why it switched to text"
    )
    room_mode: Mapped[str] = mapped_column(
        String(20),
        server_default=sql_text("'one_screen'"),
        comment="one_screen / three_screens",
    )
    plan: Mapped[Any] = mapped_column(
        JSONB, comment="Planned questions for each interviewer"
    )
    plan_position: Mapped[int] = mapped_column(
        Integer, server_default=sql_text("0"), comment="Current place in the plan"
    )
    interviewers: Mapped[Any] = mapped_column(
        JSONB,
        comment="Copy of the interviewers used, so later edits do not change this interview",
    )
    max_questions: Mapped[int] = mapped_column(
        Integer, server_default=sql_text("7"), comment="Most main questions"
    )
    followups_per_answer: Mapped[int] = mapped_column(
        Integer, server_default=sql_text("1"), comment="Most follow-ups for one answer"
    )
    max_hints: Mapped[int] = mapped_column(
        Integer,
        server_default=sql_text("1"),
        comment="Most hints allowed for one question",
    )
    deadline_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), comment="Time limit"
    )
    paused_seconds: Mapped[int] = mapped_column(
        Integer, server_default=sql_text("0"), comment="Paused time"
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=sql_text("now()"),
        comment="Last contact with the candidate",
    )
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When it ended"
    )
    end_reason: Mapped[str] = mapped_column(
        String(40),
        server_default=sql_text("''"),
        comment="completed / time_up / left / error",
    )
    provider_session_id: Mapped[str | None] = mapped_column(
        String(200), comment="Session ID from the voice service"
    )


class InterviewTurn(AuditedBase):
    __tablename__ = "interview_turn"
    __table_args__ = (
        CheckConstraint(
            "speaker IN ('hr', 'field', 'management', 'candidate')",
            name="ck_interview_turn_speaker_allowed",
        ),
        CheckConstraint(
            "kind IN ('question', 'answer', 'followup', 'hint', 'closing')",
            name="ck_interview_turn_kind_allowed",
        ),
        CheckConstraint(
            "input_mode IN ('voice', 'text', '')",
            name="ck_interview_turn_input_mode_allowed",
        ),
        CheckConstraint(
            "source IN ('ai', 'candidate', 'plan', '')",
            name="ck_interview_turn_source_allowed",
        ),
        Index(
            "uq_interview_turn_session_id_position",
            "session_id",
            "position",
            unique=True,
            postgresql_where=sql_text("deleted_at IS NULL"),
        ),
        Index(
            "uq_interview_turn_session_id_client_request_id",
            "session_id",
            "client_request_id",
            unique=True,
            postgresql_where=sql_text("deleted_at IS NULL"),
        ),
        {"comment": "Each thing said in the interview"},
    )

    session_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("interview_session.id"),
        index=True,
        comment="The interview",
    )
    position: Mapped[int] = mapped_column(Integer, comment="Order")
    speaker: Mapped[str] = mapped_column(
        String(20), comment="hr / field / management / candidate"
    )
    kind: Mapped[str] = mapped_column(
        String(20), comment="question / answer / followup / hint / closing"
    )
    text: Mapped[str] = mapped_column(Text, comment="What was said")
    skill: Mapped[str] = mapped_column(
        String(200), server_default=sql_text("''"), comment="Skill this question tests"
    )
    parent_turn_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("interview_turn.id"),
        index=True,
        comment="For follow-ups, hints and answers: the turn it belongs to",
    )
    input_mode: Mapped[str] = mapped_column(
        String(20),
        server_default=sql_text("''"),
        comment="voice / text (blank for the AI)",
    )
    source: Mapped[str] = mapped_column(
        String(20), server_default=sql_text("''"), comment="ai / candidate / plan"
    )
    client_request_id: Mapped[str | None] = mapped_column(
        String(40), comment="Stops the same turn being saved twice"
    )
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When speaking started"
    )
    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When speaking ended"
    )
