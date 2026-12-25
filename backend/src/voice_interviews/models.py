from datetime import datetime
from typing import Any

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


class InterviewInvitation(AuditedBase):
    """Lets one person join their voice interview, with or without a campaign."""

    __tablename__ = "interview_invitation"
    __table_args__ = (
        CheckConstraint(
            "recording_mode IN ('off', 'audio', 'video')",
            name="ck_interview_invitation_recording_mode_allowed",
        ),
        CheckConstraint(
            "minutes BETWEEN 5 AND 90", name="ck_interview_invitation_minutes"
        ),
        CheckConstraint("ends_at > starts_at", name="ck_interview_invitation_order"),
        CheckConstraint(
            "place IN ('virtual', 'in_person')",
            name="ck_interview_invitation_place_allowed",
        ),
        # A code can be used again after its invitation was withdrawn
        Index(
            "uq_interview_invitation_code_hash",
            "code_hash",
            unique=True,
            postgresql_where=text("revoked_at IS NULL AND deleted_at IS NULL"),
        ),
        Index(
            "uq_interview_invitation_application_id",
            "application_id",
            unique=True,
            postgresql_where=text("revoked_at IS NULL AND deleted_at IS NULL"),
        ),
        {"comment": "Invitations to a voice interview; only hashes are saved"},
    )

    application_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("application.id"), comment="Whose"
    )
    step_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("campaign_step.id"),
        index=True,
        comment="Interview step of the campaign. Empty without a campaign",
    )
    token_hash: Mapped[str] = mapped_column(
        String(200), unique=True, comment="Hash of the link's token"
    )
    code_hash: Mapped[str] = mapped_column(
        String(64), comment="Keyed hash of the code people can type"
    )
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), comment="From")
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), comment="Until")
    time_zone: Mapped[str] = mapped_column(
        String(64), server_default=text("'Asia/Kolkata'"), comment="IANA timezone"
    )
    minutes: Mapped[int] = mapped_column(Integer, comment="Time limit, 5 to 90")
    place: Mapped[str] = mapped_column(
        String(20), server_default=text("'virtual'"), comment="virtual / in_person"
    )
    address: Mapped[str] = mapped_column(
        String(500), server_default=text("''"), comment="Where to come, in person"
    )
    room_name: Mapped[str] = mapped_column(
        String(100), server_default=text("''"), comment="Such as Room 2, in person"
    )
    recording_mode: Mapped[str] = mapped_column(
        String(10), server_default=text("'audio'"), comment="off / audio / video"
    )
    questions: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB,
        server_default=text("'[]'::jsonb"),
        comment="Questions the team added: [{text, skill, asked_by, is_practical}]",
    )
    group_discussion: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB(none_as_null=True),
        comment="Setup of the group discussion with its topic, copied when it was sent",
    )
    proctoring: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB(none_as_null=True),
        comment="{is_enabled, settings} of the camera checks, copied when it was sent",
    )
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="Withdrawn or replaced"
    )
    no_show_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="The time passed and nobody joined"
    )
    consent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="Agreed to the AI interview and its recording"
    )
    consent_version: Mapped[int | None] = mapped_column(
        Integer, comment="Version of the notice they agreed to"
    )
    consent_recording: Mapped[str | None] = mapped_column(
        String(10), comment="Recording they agreed to: off / audio / video"
    )
    consent_proctoring: Mapped[bool | None] = mapped_column(
        Boolean, comment="Their answer about camera checks. Empty: not asked"
    )


class VoiceSession(AuditedBase):
    """The live call of one attempt, and the state needed to go on after a crash."""

    __tablename__ = "voice_session"
    __table_args__ = (
        CheckConstraint(
            "status IN ('ready', 'live', 'finished', 'failed', 'no_show')",
            name="ck_voice_session_status_allowed",
        ),
        CheckConstraint(
            "evaluation_status IN ('none', 'processing', 'ready', 'failed')",
            name="ck_voice_session_evaluation_status_allowed",
        ),
        Index("ix_voice_session_status_lease_expires_at", "status", "lease_expires_at"),
        Index("ix_voice_session_organisation_id_status", "organisation_id", "status"),
        {"comment": "Live calls of voice interviews"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("organisation.id"), comment="Owner organisation"
    )
    application_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("application.id"), index=True, comment="Whose"
    )
    attempt_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("attempt.id"), unique=True, comment="Try"
    )
    invitation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("interview_invitation.id"),
        index=True,
        comment="Invitation it was started with",
    )
    room: Mapped[str] = mapped_column(
        String(100), unique=True, comment="LiveKit room name"
    )
    status: Mapped[str] = mapped_column(
        String(20),
        server_default=text("'ready'"),
        comment="ready / live / finished / failed / no_show",
    )
    end_reason: Mapped[str | None] = mapped_column(
        String(30), comment="Why it ended, as in the live contract"
    )
    plan: Mapped[dict[str, Any]] = mapped_column(
        JSONB, comment="Live plan at the start. It never changes and has no answer keys"
    )
    plan_hash: Mapped[str] = mapped_column(
        String(64), comment="SHA-256 of the plan, to show that it did not change"
    )
    contract_version: Mapped[int] = mapped_column(
        Integer, comment="Version of the live contract the plan follows"
    )
    recording_mode: Mapped[str] = mapped_column(
        String(10), server_default=text("'off'"), comment="What they agreed to"
    )
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When an interviewer first took over"
    )
    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When it ended"
    )
    candidate_seen_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="Latest moment the candidate was in the room"
    )
    lease_worker: Mapped[str | None] = mapped_column(
        String(100), comment="Agent process that runs the interview"
    )
    lease_epoch: Mapped[int] = mapped_column(
        Integer,
        server_default=text("0"),
        comment="Goes up with each new owner, so an old one cannot write",
    )
    lease_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="Without a heartbeat, another may take over"
    )
    checkpoint: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB(none_as_null=True), comment="Latest state of the interview"
    )
    checkpoint_sequence: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), comment="Goes up within one epoch"
    )
    checkpoint_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When the state was saved"
    )
    latency: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB(none_as_null=True), comment="Reply times, for technical people"
    )
    discussion_summary: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB(none_as_null=True),
        comment="Facts of the group discussion: speaking time, points. Never a mark",
    )
    discussion_ledger: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB(none_as_null=True),
        comment="Every point of the group discussion, who made it and who answered it",
    )
    evaluation_status: Mapped[str] = mapped_column(
        String(20),
        server_default=text("'none'"),
        comment="none / processing / ready / failed",
    )


def _session_id() -> Mapped[str]:
    return mapped_column(
        String(ID_LENGTH), ForeignKey("voice_session.id"), comment="Interview"
    )


def _turn_id(comment: str) -> Mapped[str | None]:
    return mapped_column(
        String(ID_LENGTH), ForeignKey("interview_turn.id"), index=True, comment=comment
    )


class TranscriptLine(AuditedBase):
    """What was said, by anyone, in order."""

    __tablename__ = "interview_transcript"
    __table_args__ = (
        CheckConstraint(
            "speaker IN ('candidate', 'agent')",
            name="ck_interview_transcript_speaker_allowed",
        ),
        Index(
            "ix_interview_transcript_session_id_started_at", "session_id", "started_at"
        ),
        {"comment": "Spoken words of voice interviews"},
    )

    session_id: Mapped[str] = _session_id()
    seq: Mapped[int] = mapped_column(Integer, comment="Order inside one agent process")
    speaker: Mapped[str] = mapped_column(String(20), comment="candidate / agent")
    agent_name: Mapped[str] = mapped_column(
        String(120), server_default=text("''"), comment="Which interviewer spoke"
    )
    speaker_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH), comment="Person of the plan who spoke. Empty: candidate"
    )
    turn_id: Mapped[str | None] = _turn_id("Question that was open")
    body: Mapped[str] = mapped_column(Text, comment="The words")
    was_interrupted: Mapped[bool] = mapped_column(
        server_default=text("false"), comment="Someone spoke over it"
    )
    interrupted_by: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        comment="candidate, or the person of the plan who cut in",
    )
    round_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        comment="Round of the plan. Empty: saved before rounds were noted",
    )
    phase: Mapped[str | None] = mapped_column(
        String(20), comment="gd_opening / gd_discussion / gd_conclusion / interview"
    )
    is_fixed_line: Mapped[bool] = mapped_column(
        server_default=text("false"),
        comment="A set phrase, such as a time warning. Not an argument",
    )
    longest_pause_ms: Mapped[int | None] = mapped_column(
        Integer, comment="Longest pause between two words. Empty: not measured"
    )
    long_pauses: Mapped[int | None] = mapped_column(
        Integer, comment="Pauses of 2 seconds or more. Empty: not measured"
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), comment="When it began"
    )
    ended_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), comment="When it ended"
    )


class InterviewEvent(AuditedBase):
    """Something that happened in the call. Never a reason to change a mark."""

    __tablename__ = "interview_event"
    __table_args__ = (
        CheckConstraint(
            "review IN ('concern', 'no_problem', 'not_sure')",
            name="ck_interview_event_review_allowed",
        ),
        Index("ix_interview_event_session_id_type", "session_id", "type"),
        {"comment": "Events of voice interviews"},
    )

    session_id: Mapped[str] = _session_id()
    type: Mapped[str] = mapped_column(
        String(20),
        comment="guardrail / system / control / integrity / language / hint / evidence / "
        "discussion",
    )
    category: Mapped[str] = mapped_column(String(60), comment="What happened")
    detail: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="A short explanation"
    )
    turn_id: Mapped[str | None] = _turn_id("Question that was open")
    happened_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), comment="When it happened"
    )
    confidence: Mapped[int | None] = mapped_column(
        Integer, comment="0 to 100, only for automatic analysis"
    )
    review: Mapped[str | None] = mapped_column(
        String(20), comment="concern / no_problem / not_sure, set by a person"
    )
    review_note: Mapped[str | None] = mapped_column(Text, comment="Words of the person")
    reviewed_by: Mapped[str | None] = mapped_column(
        String(ID_LENGTH), ForeignKey("app_user.id"), index=True, comment="Who looked"
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When they looked"
    )


class ChatMessage(AuditedBase):
    """One message of the interview chat. Its ID comes from the sender."""

    __tablename__ = "interview_chat_message"
    __table_args__ = (
        CheckConstraint(
            "sender IN ('candidate', 'agent')",
            name="ck_interview_chat_message_sender_allowed",
        ),
        Index("ix_interview_chat_message_session_id_sent_at", "session_id", "sent_at"),
        {"comment": "Chat of voice interviews. Code in it is never run"},
    )

    session_id: Mapped[str] = _session_id()
    sender: Mapped[str] = mapped_column(String(20), comment="candidate / agent")
    agent_name: Mapped[str] = mapped_column(
        String(120), server_default=text("''"), comment="Which interviewer wrote"
    )
    turn_id: Mapped[str | None] = _turn_id("Question it belongs to")
    body: Mapped[str] = mapped_column(Text, comment="Plain text, never shown as HTML")
    is_code: Mapped[bool] = mapped_column(
        server_default=text("false"), comment="Shown in a fixed-width font"
    )
    sent_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), comment="When it was sent"
    )


class InterviewError(AuditedBase):
    """A technical problem. Only platform admins can read it."""

    __tablename__ = "interview_error"
    __table_args__ = (
        Index("ix_interview_error_created_at", "created_at"),
        {"comment": "Technical problems of voice interviews, without secrets"},
    )

    session_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("voice_session.id"),
        index=True,
        comment="Interview",
    )
    component: Mapped[str] = mapped_column(String(60), comment="Part that failed")
    operation: Mapped[str] = mapped_column(String(100), comment="What it was doing")
    error_type: Mapped[str] = mapped_column(String(100), comment="Kind of error")
    message: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="Safe text, never candidate words"
    )
    stack: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="Files and lines only"
    )
    details: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        server_default=text("'{}'::jsonb"),
        comment="correlation_id, agent_id, question_id",
    )
    retries: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), comment="How often it was tried again"
    )
    is_recovered: Mapped[bool] = mapped_column(
        server_default=text("false"), comment="Whether the interview went on"
    )
    happened_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), comment="When it happened"
    )


class InterviewEvaluation(AuditedBase):
    """An AI assessment with evidence. A person makes the decision."""

    __tablename__ = "interview_evaluation"
    __table_args__ = ({"comment": "Assessments of voice interviews, with evidence"},)

    session_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("voice_session.id"),
        unique=True,
        comment="One assessment for each interview",
    )
    summary: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="What was shown and what is open"
    )
    questions: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB,
        server_default=text("'[]'::jsonb"),
        comment="[{turn_id, level, evidence, reason, missing}]",
    )
    skills: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB,
        server_default=text("'[]'::jsonb"),
        comment="[{skill, level, evidence, reason}]",
    )
    limitations: Mapped[list[str]] = mapped_column(
        JSONB, server_default=text("'[]'::jsonb"), comment="What it could not judge"
    )
    hints_used: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), comment="Hints the interviewers gave"
    )
    unanswered: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), comment="Questions without an answer"
    )
    prompt_version: Mapped[str] = mapped_column(
        String(20), comment="Version of the instructions"
    )
