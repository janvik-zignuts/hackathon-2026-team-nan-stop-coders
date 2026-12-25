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
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.models import ID_LENGTH, AuditedBase

# Saves None as an empty column instead of the JSON value null
NullableJSONB = JSONB(none_as_null=True)  # type: ignore[no-untyped-call]


class Interview(AuditedBase):
    """One live interview of one candidate."""

    __tablename__ = "interview"
    __table_args__ = (
        CheckConstraint(
            "status IN ('scheduled', 'live', 'completed', 'failed')",
            name="ck_interview_status_allowed",
        ),
        CheckConstraint(
            "end_reason IN ('completed', 'time_up', 'abusive', 'candidate_left', "
            "'candidate_paused', 'candidate_ended', 'error')",
            name="ck_interview_end_reason_allowed",
        ),
        CheckConstraint(
            "recording_status IN ('recording', 'ready', 'failed', 'removed')",
            name="ck_interview_recording_status_allowed",
        ),
        Index(
            "ix_interview_recording_key",
            "recording_key",
            postgresql_where=text("recording_key IS NOT NULL"),
        ),
        Index("ix_interview_organisation_id_status", "organisation_id", "status"),
        # Scoring looks for ended interviews of every organisation
        Index("ix_interview_status_ended_at", "status", "ended_at"),
        {"comment": "Live interviews, one row for each candidate call"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("organisation.id"), comment="The organisation"
    )
    attempt_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("attempt.id"),
        index=True,
        comment="The candidate's try at the interview round. A lost call can add a row",
    )
    status: Mapped[str] = mapped_column(
        String(20),
        server_default=text("'scheduled'"),
        comment="scheduled / live / completed / failed",
    )
    live_plan: Mapped[dict[str, Any] | None] = mapped_column(
        NullableJSONB,
        comment="What the voice agent reads; empty until the plan is built. No answer keys",
    )
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When the agent first read the plan"
    )
    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When the call ended"
    )
    end_reason: Mapped[str | None] = mapped_column(
        String(20),
        comment="completed / time_up / abusive / candidate_left / candidate_paused / candidate_ended / error",
    )
    latency_summary: Mapped[dict[str, Any] | None] = mapped_column(
        NullableJSONB, comment="How fast the agent answered, in milliseconds"
    )
    recording_status: Mapped[str | None] = mapped_column(
        String(20),
        comment="recording / ready / failed / removed. Empty: not recorded",
    )
    recording_id: Mapped[str | None] = mapped_column(
        String(100), comment="ID of the recording at LiveKit"
    )
    recording_key: Mapped[str | None] = mapped_column(
        String(300), comment="Name in storage. Empty again once the file is deleted"
    )
    recording_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="Second 0 of the recording"
    )
    recording_seconds: Mapped[int | None] = mapped_column(
        Integer, comment="Length of the recording"
    )

    # Filled by the plan builder. Its tables do not exist yet, so there are no foreign keys
    template_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH), comment="Interview template"
    )
    template_version: Mapped[int | None] = mapped_column(
        Integer, comment="Template version used"
    )
    template_snapshot: Mapped[dict[str, Any] | None] = mapped_column(
        NullableJSONB, comment="Template at the time; never sent to the agent"
    )
    resume_doc_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH), comment="Candidate's resume"
    )
    jd_text: Mapped[str | None] = mapped_column(Text, comment="Job description")
    candidate_name: Mapped[str | None] = mapped_column(String(200), comment="Full name")
    candidate_email: Mapped[str | None] = mapped_column(
        String(200), comment="Never sent to the agent"
    )
    link_token_hash: Mapped[str | None] = mapped_column(
        String(200), unique=True, comment="Hash of the candidate link's token"
    )
    link_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="Candidate link stops working after this"
    )


class InterviewPlanItem(AuditedBase):
    """Progress of one planned question; its text stays in the live plan."""

    __tablename__ = "interview_plan_item"
    __table_args__ = (
        # The ID in the plan is unique only inside its interview
        UniqueConstraint(
            "interview_id",
            "plan_item_id",
            name="uq_interview_plan_item_interview_id_plan_item_id",
        ),
        CheckConstraint(
            "status IN ('pending', 'asked', 'skipped')",
            name="ck_interview_plan_item_status_allowed",
        ),
        {"comment": "Which planned questions were asked; created when a call starts"},
    )

    interview_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("interview.id"), comment="The interview"
    )
    plan_item_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), comment="The item's ID in the live plan"
    )
    round_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), comment="The item's round in the live plan"
    )
    ord: Mapped[int] = mapped_column(Integer, comment="Position in the round")
    status: Mapped[str] = mapped_column(
        String(20),
        server_default=text("'pending'"),
        comment="pending / asked / skipped",
    )


class VoiceQuestion(AuditedBase):
    """One question the agent asked, with its answer. The agent creates the ID."""

    __tablename__ = "voice_question"
    __table_args__ = (
        # The foreign keys below include the interview, so a question can never point at
        # a record of another interview
        UniqueConstraint(
            "id", "interview_id", name="uq_voice_question_id_interview_id"
        ),
        ForeignKeyConstraint(
            ["parent_question_id", "interview_id"],
            ["voice_question.id", "voice_question.interview_id"],
            name="fk_voice_question_parent_question_id",
        ),
        ForeignKeyConstraint(
            ["interview_id", "plan_item_id"],
            ["interview_plan_item.interview_id", "interview_plan_item.plan_item_id"],
            name="fk_voice_question_plan_item_id",
        ),
        CheckConstraint(
            "source IN ('bank', 'resume', 'jd', 'follow_up', 'probe')",
            name="ck_voice_question_source_allowed",
        ),
        CheckConstraint(
            "difficulty IN ('easy', 'medium', 'hard')",
            name="ck_voice_question_difficulty_allowed",
        ),
        Index("ix_voice_question_interview_id_asked_at", "interview_id", "asked_at"),
        Index(
            "ix_voice_question_interview_id_plan_item_id",
            "interview_id",
            "plan_item_id",
        ),
        {"comment": "Questions and answers of a call; used for scoring"},
    )

    interview_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("interview.id"), comment="The interview"
    )
    round_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), comment="Round in the live plan"
    )
    agent_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), comment="Interviewer in the live plan who asked it"
    )
    plan_item_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH), comment="Planned item; empty for live questions"
    )
    parent_question_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH), index=True, comment="Question that this one follows up on"
    )
    source: Mapped[str] = mapped_column(
        String(20), comment="bank / resume / jd / follow_up / probe"
    )
    text: Mapped[str] = mapped_column(Text, comment="The question as asked")
    skill: Mapped[str | None] = mapped_column(Text, comment="Skill it checks")
    difficulty: Mapped[str | None] = mapped_column(
        String(20), comment="easy / medium / hard"
    )
    asked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), comment="When it was asked"
    )
    answer_text: Mapped[str | None] = mapped_column(
        Text, comment="Full answer; empty (null) while not answered"
    )
    answered_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="End of the last part of the answer"
    )
    turn_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("interview_turn.id"),
        index=True,
        comment="The same question in the interview round, which is what gets marked",
    )


class TranscriptTurn(AuditedBase):
    """One thing that was said in a call. The agent creates the ID."""

    __tablename__ = "transcript_turn"
    __table_args__ = (
        CheckConstraint(
            "speaker IN ('candidate', 'agent')",
            name="ck_transcript_turn_speaker_allowed",
        ),
        # Not unique: an agent that restarts counts from the beginning again
        Index("ix_transcript_turn_interview_id_seq", "interview_id", "seq"),
        {"comment": "Everything that was said in a call"},
    )

    interview_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("interview.id"), comment="The interview"
    )
    seq: Mapped[int] = mapped_column(Integer, comment="Order in the call")
    speaker: Mapped[str] = mapped_column(String(20), comment="candidate / agent")
    agent_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH), comment="Interviewer in the live plan"
    )
    text: Mapped[str] = mapped_column(Text, comment="What was said")
    interrupted: Mapped[bool] = mapped_column(
        Boolean, comment="The candidate spoke over the agent; text is what was heard"
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), comment="Start of speech"
    )
    ended_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), comment="End of speech"
    )


class InterviewEvent(AuditedBase):
    """A guardrail or system event of an interview. The agent creates the ID."""

    __tablename__ = "interview_event"
    __table_args__ = (
        CheckConstraint(
            "type IN ('guardrail', 'system')", name="ck_interview_event_type_allowed"
        ),
        Index("ix_interview_event_interview_id_at", "interview_id", "at"),
        {"comment": "Guardrail and system events of an interview"},
    )

    interview_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("interview.id"), comment="The interview"
    )
    type: Mapped[str] = mapped_column(String(20), comment="guardrail / system")
    category: Mapped[str] = mapped_column(Text, comment="Such as plan_invalid")
    detail: Mapped[str] = mapped_column(Text, comment="Short explanation")
    at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), comment="When it happened"
    )
