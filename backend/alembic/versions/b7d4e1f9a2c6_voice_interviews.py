"""Voice interviews: invitations, live sessions, transcripts and recordings

Adds eight tables, and columns to `attempt` and `interview_turn`. No row is changed or
removed.

Revision ID: b7d4e1f9a2c6
Revises: f2c7a9e4b6d8
Create Date: 2026-12-25 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "b7d4e1f9a2c6"
down_revision: str | None = "f2c7a9e4b6d8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ID = sa.String(length=36)


def upgrade() -> None:
    # An interview without a campaign has no step and no skill of a campaign
    op.alter_column(
        "attempt",
        "step_id",
        existing_type=ID,
        nullable=True,
        comment="Step. Empty for an interview without a campaign",
        existing_comment="Step",
    )
    op.create_index(
        "uq_attempt_application_id_direct_number",
        "attempt",
        ["application_id", "number"],
        unique=True,
        postgresql_where=sa.text("step_id IS NULL AND deleted_at IS NULL"),
    )
    op.create_index(
        "uq_attempt_application_id_direct_unfinished",
        "attempt",
        ["application_id"],
        unique=True,
        postgresql_where=sa.text(
            "step_id IS NULL AND state <> 'submitted' AND deleted_at IS NULL"
        ),
    )

    op.alter_column(
        "interview_turn",
        "skill_id",
        existing_type=ID,
        nullable=True,
        comment="Skill. Empty for an interview without a campaign",
        existing_comment="Skill",
    )
    op.add_column(
        "interview_turn",
        sa.Column(
            "skill_name",
            sa.String(length=200),
            server_default=sa.text("''"),
            nullable=False,
            comment="Skill as the voice interview used it",
        ),
    )
    op.add_column(
        "interview_turn",
        sa.Column(
            "origin",
            sa.String(length=20),
            server_default=sa.text("'predefined'"),
            nullable=False,
            comment="predefined / dynamic / follow_up / clarification / verification",
        ),
    )
    op.add_column(
        "interview_turn",
        sa.Column(
            "agent_id",
            ID,
            nullable=True,
            comment="Interviewer in the plan of the voice interview",
        ),
    )
    op.add_column(
        "interview_turn",
        sa.Column(
            "context_ref",
            sa.String(length=200),
            server_default=sa.text("''"),
            nullable=False,
            comment="What the question is based on",
        ),
    )
    op.add_column(
        "interview_turn",
        sa.Column(
            "status",
            sa.String(length=20),
            nullable=True,
            comment="asked / answered / unanswered. Empty for a written interview",
        ),
    )
    op.create_check_constraint(
        "ck_interview_turn_origin_allowed",
        "interview_turn",
        "origin IN ('predefined', 'dynamic', 'follow_up', 'clarification', 'verification')",
    )
    op.create_check_constraint(
        "ck_interview_turn_status_allowed",
        "interview_turn",
        "status IN ('asked', 'answered', 'unanswered')",
    )
    op.create_table_comment(
        "interview_turn",
        "Questions and answers of an interview, written or by voice",
        existing_comment="Questions and answers of an interview. No recording is kept",
    )

    op.create_table(
        "interview_invitation",
        sa.Column(
            "application_id", sa.String(length=36), nullable=False, comment="Whose"
        ),
        sa.Column(
            "step_id",
            sa.String(length=36),
            nullable=True,
            comment="Interview step of the campaign. Empty without a campaign",
        ),
        sa.Column(
            "token_hash",
            sa.String(length=200),
            nullable=False,
            comment="Hash of the link's token",
        ),
        sa.Column(
            "code_hash",
            sa.String(length=64),
            nullable=False,
            comment="Keyed hash of the code people can type",
        ),
        sa.Column(
            "starts_at", sa.DateTime(timezone=True), nullable=False, comment="From"
        ),
        sa.Column(
            "ends_at", sa.DateTime(timezone=True), nullable=False, comment="Until"
        ),
        sa.Column(
            "time_zone",
            sa.String(length=64),
            server_default=sa.text("'Asia/Kolkata'"),
            nullable=False,
            comment="IANA timezone",
        ),
        sa.Column(
            "minutes", sa.Integer(), nullable=False, comment="Time limit, 5 to 90"
        ),
        sa.Column(
            "recording_mode",
            sa.String(length=10),
            server_default=sa.text("'audio'"),
            nullable=False,
            comment="off / audio / video",
        ),
        sa.Column(
            "questions",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
            comment="Questions the team added: [{text, skill, asked_by, is_practical}]",
        ),
        sa.Column(
            "revoked_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Withdrawn or replaced",
        ),
        sa.Column(
            "no_show_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="The time passed and nobody joined",
        ),
        sa.Column(
            "consent_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Agreed to the AI interview and its recording",
        ),
        sa.Column(
            "consent_version",
            sa.Integer(),
            nullable=True,
            comment="Version of the notice they agreed to",
        ),
        sa.Column(
            "consent_recording",
            sa.String(length=10),
            nullable=True,
            comment="Recording they agreed to: off / audio / video",
        ),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.String(length=36), nullable=True),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
        sa.CheckConstraint(
            "recording_mode IN ('off', 'audio', 'video')",
            name="ck_interview_invitation_recording_mode_allowed",
        ),
        sa.CheckConstraint("ends_at > starts_at", name="ck_interview_invitation_order"),
        sa.CheckConstraint(
            "minutes BETWEEN 5 AND 90", name="ck_interview_invitation_minutes"
        ),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["application.id"],
            name=op.f("fk_interview_invitation_application_id"),
        ),
        sa.ForeignKeyConstraint(
            ["step_id"],
            ["campaign_step.id"],
            name=op.f("fk_interview_invitation_step_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_interview_invitation")),
        sa.UniqueConstraint(
            "token_hash", name=op.f("uq_interview_invitation_token_hash")
        ),
        comment="Invitations to a voice interview; only hashes are saved",
    )
    op.create_index(
        op.f("ix_interview_invitation_step_id"),
        "interview_invitation",
        ["step_id"],
        unique=False,
    )
    op.create_index(
        "uq_interview_invitation_application_id",
        "interview_invitation",
        ["application_id"],
        unique=True,
        postgresql_where=sa.text("revoked_at IS NULL AND deleted_at IS NULL"),
    )
    op.create_index(
        "uq_interview_invitation_code_hash",
        "interview_invitation",
        ["code_hash"],
        unique=True,
        postgresql_where=sa.text("revoked_at IS NULL AND deleted_at IS NULL"),
    )
    op.create_table(
        "voice_session",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column(
            "application_id", sa.String(length=36), nullable=False, comment="Whose"
        ),
        sa.Column("attempt_id", sa.String(length=36), nullable=False, comment="Try"),
        sa.Column(
            "invitation_id",
            sa.String(length=36),
            nullable=False,
            comment="Invitation it was started with",
        ),
        sa.Column(
            "room", sa.String(length=100), nullable=False, comment="LiveKit room name"
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'ready'"),
            nullable=False,
            comment="ready / live / finished / failed / no_show",
        ),
        sa.Column(
            "end_reason",
            sa.String(length=30),
            nullable=True,
            comment="Why it ended, as in the live contract",
        ),
        sa.Column(
            "plan",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            comment="Live plan at the start. It never changes and has no answer keys",
        ),
        sa.Column(
            "plan_hash",
            sa.String(length=64),
            nullable=False,
            comment="SHA-256 of the plan, to show that it did not change",
        ),
        sa.Column(
            "contract_version",
            sa.Integer(),
            nullable=False,
            comment="Version of the live contract the plan follows",
        ),
        sa.Column(
            "recording_mode",
            sa.String(length=10),
            server_default=sa.text("'off'"),
            nullable=False,
            comment="What they agreed to",
        ),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When an interviewer first took over",
        ),
        sa.Column(
            "ended_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When it ended",
        ),
        sa.Column(
            "candidate_seen_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Latest moment the candidate was in the room",
        ),
        sa.Column(
            "lease_worker",
            sa.String(length=100),
            nullable=True,
            comment="Agent process that runs the interview",
        ),
        sa.Column(
            "lease_epoch",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Goes up with each new owner, so an old one cannot write",
        ),
        sa.Column(
            "lease_expires_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Without a heartbeat, another may take over",
        ),
        sa.Column(
            "checkpoint",
            postgresql.JSONB(none_as_null=True, astext_type=sa.Text()),
            nullable=True,
            comment="Latest state of the interview",
        ),
        sa.Column(
            "checkpoint_sequence",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Goes up within one epoch",
        ),
        sa.Column(
            "checkpoint_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When the state was saved",
        ),
        sa.Column(
            "latency",
            postgresql.JSONB(none_as_null=True, astext_type=sa.Text()),
            nullable=True,
            comment="Reply times, for technical people",
        ),
        sa.Column(
            "evaluation_status",
            sa.String(length=20),
            server_default=sa.text("'none'"),
            nullable=False,
            comment="none / processing / ready / failed",
        ),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.String(length=36), nullable=True),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
        sa.CheckConstraint(
            "evaluation_status IN ('none', 'processing', 'ready', 'failed')",
            name="ck_voice_session_evaluation_status_allowed",
        ),
        sa.CheckConstraint(
            "status IN ('ready', 'live', 'finished', 'failed', 'no_show')",
            name="ck_voice_session_status_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["application.id"],
            name=op.f("fk_voice_session_application_id"),
        ),
        sa.ForeignKeyConstraint(
            ["attempt_id"], ["attempt.id"], name=op.f("fk_voice_session_attempt_id")
        ),
        sa.ForeignKeyConstraint(
            ["invitation_id"],
            ["interview_invitation.id"],
            name=op.f("fk_voice_session_invitation_id"),
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_voice_session_organisation_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_voice_session")),
        sa.UniqueConstraint("attempt_id", name=op.f("uq_voice_session_attempt_id")),
        sa.UniqueConstraint("room", name=op.f("uq_voice_session_room")),
        comment="Live calls of voice interviews",
    )
    op.create_index(
        op.f("ix_voice_session_application_id"),
        "voice_session",
        ["application_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_voice_session_invitation_id"),
        "voice_session",
        ["invitation_id"],
        unique=False,
    )
    op.create_index(
        "ix_voice_session_organisation_id_status",
        "voice_session",
        ["organisation_id", "status"],
        unique=False,
    )
    op.create_index(
        "ix_voice_session_status_lease_expires_at",
        "voice_session",
        ["status", "lease_expires_at"],
        unique=False,
    )
    op.create_table(
        "interview_transcript",
        sa.Column(
            "session_id", sa.String(length=36), nullable=False, comment="Interview"
        ),
        sa.Column(
            "seq",
            sa.Integer(),
            nullable=False,
            comment="Order inside one agent process",
        ),
        sa.Column(
            "speaker", sa.String(length=20), nullable=False, comment="candidate / agent"
        ),
        sa.Column(
            "agent_name",
            sa.String(length=120),
            server_default=sa.text("''"),
            nullable=False,
            comment="Which interviewer spoke",
        ),
        sa.Column(
            "turn_id",
            sa.String(length=36),
            nullable=True,
            comment="Question that was open",
        ),
        sa.Column("body", sa.Text(), nullable=False, comment="The words"),
        sa.Column(
            "was_interrupted",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="Someone spoke over it",
        ),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=False,
            comment="When it began",
        ),
        sa.Column(
            "ended_at",
            sa.DateTime(timezone=True),
            nullable=False,
            comment="When it ended",
        ),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.String(length=36), nullable=True),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
        sa.CheckConstraint(
            "speaker IN ('candidate', 'agent')",
            name="ck_interview_transcript_speaker_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["voice_session.id"],
            name=op.f("fk_interview_transcript_session_id"),
        ),
        sa.ForeignKeyConstraint(
            ["turn_id"],
            ["interview_turn.id"],
            name=op.f("fk_interview_transcript_turn_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_interview_transcript")),
        comment="Spoken words of voice interviews",
    )
    op.create_index(
        "ix_interview_transcript_session_id_started_at",
        "interview_transcript",
        ["session_id", "started_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_interview_transcript_turn_id"),
        "interview_transcript",
        ["turn_id"],
        unique=False,
    )
    op.create_table(
        "interview_event",
        sa.Column(
            "session_id", sa.String(length=36), nullable=False, comment="Interview"
        ),
        sa.Column(
            "type",
            sa.String(length=20),
            nullable=False,
            comment="guardrail / system / control / integrity / language / hint / evidence",
        ),
        sa.Column(
            "category", sa.String(length=60), nullable=False, comment="What happened"
        ),
        sa.Column(
            "detail",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="A short explanation",
        ),
        sa.Column(
            "turn_id",
            sa.String(length=36),
            nullable=True,
            comment="Question that was open",
        ),
        sa.Column(
            "happened_at",
            sa.DateTime(timezone=True),
            nullable=False,
            comment="When it happened",
        ),
        sa.Column(
            "confidence",
            sa.Integer(),
            nullable=True,
            comment="0 to 100, only for automatic analysis",
        ),
        sa.Column(
            "review",
            sa.String(length=20),
            nullable=True,
            comment="concern / no_problem / not_sure, set by a person",
        ),
        sa.Column(
            "review_note", sa.Text(), nullable=True, comment="Words of the person"
        ),
        sa.Column(
            "reviewed_by", sa.String(length=36), nullable=True, comment="Who looked"
        ),
        sa.Column(
            "reviewed_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When they looked",
        ),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.String(length=36), nullable=True),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
        sa.CheckConstraint(
            "review IN ('concern', 'no_problem', 'not_sure')",
            name="ck_interview_event_review_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["reviewed_by"],
            ["app_user.id"],
            name=op.f("fk_interview_event_reviewed_by"),
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["voice_session.id"],
            name=op.f("fk_interview_event_session_id"),
        ),
        sa.ForeignKeyConstraint(
            ["turn_id"], ["interview_turn.id"], name=op.f("fk_interview_event_turn_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_interview_event")),
        comment="Events of voice interviews",
    )
    op.create_index(
        op.f("ix_interview_event_reviewed_by"),
        "interview_event",
        ["reviewed_by"],
        unique=False,
    )
    op.create_index(
        "ix_interview_event_session_id_type",
        "interview_event",
        ["session_id", "type"],
        unique=False,
    )
    op.create_index(
        op.f("ix_interview_event_turn_id"), "interview_event", ["turn_id"], unique=False
    )
    op.create_table(
        "interview_chat_message",
        sa.Column(
            "session_id", sa.String(length=36), nullable=False, comment="Interview"
        ),
        sa.Column(
            "sender", sa.String(length=20), nullable=False, comment="candidate / agent"
        ),
        sa.Column(
            "agent_name",
            sa.String(length=120),
            server_default=sa.text("''"),
            nullable=False,
            comment="Which interviewer wrote",
        ),
        sa.Column(
            "turn_id",
            sa.String(length=36),
            nullable=True,
            comment="Question it belongs to",
        ),
        sa.Column(
            "body", sa.Text(), nullable=False, comment="Plain text, never shown as HTML"
        ),
        sa.Column(
            "is_code",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="Shown in a fixed-width font",
        ),
        sa.Column(
            "sent_at",
            sa.DateTime(timezone=True),
            nullable=False,
            comment="When it was sent",
        ),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.String(length=36), nullable=True),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
        sa.CheckConstraint(
            "sender IN ('candidate', 'agent')",
            name="ck_interview_chat_message_sender_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["voice_session.id"],
            name=op.f("fk_interview_chat_message_session_id"),
        ),
        sa.ForeignKeyConstraint(
            ["turn_id"],
            ["interview_turn.id"],
            name=op.f("fk_interview_chat_message_turn_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_interview_chat_message")),
        comment="Chat of voice interviews. Code in it is never run",
    )
    op.create_index(
        "ix_interview_chat_message_session_id_sent_at",
        "interview_chat_message",
        ["session_id", "sent_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_interview_chat_message_turn_id"),
        "interview_chat_message",
        ["turn_id"],
        unique=False,
    )
    op.create_table(
        "interview_error",
        sa.Column(
            "session_id", sa.String(length=36), nullable=False, comment="Interview"
        ),
        sa.Column(
            "component",
            sa.String(length=60),
            nullable=False,
            comment="Part that failed",
        ),
        sa.Column(
            "operation",
            sa.String(length=100),
            nullable=False,
            comment="What it was doing",
        ),
        sa.Column(
            "error_type", sa.String(length=100), nullable=False, comment="Kind of error"
        ),
        sa.Column(
            "message",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Safe text, never candidate words",
        ),
        sa.Column(
            "stack",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Files and lines only",
        ),
        sa.Column(
            "details",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
            comment="correlation_id, agent_id, question_id",
        ),
        sa.Column(
            "retries",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="How often it was tried again",
        ),
        sa.Column(
            "is_recovered",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="Whether the interview went on",
        ),
        sa.Column(
            "happened_at",
            sa.DateTime(timezone=True),
            nullable=False,
            comment="When it happened",
        ),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.String(length=36), nullable=True),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["voice_session.id"],
            name=op.f("fk_interview_error_session_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_interview_error")),
        comment="Technical problems of voice interviews, without secrets",
    )
    op.create_index(
        "ix_interview_error_created_at", "interview_error", ["created_at"], unique=False
    )
    op.create_index(
        op.f("ix_interview_error_session_id"),
        "interview_error",
        ["session_id"],
        unique=False,
    )
    op.create_table(
        "interview_evaluation",
        sa.Column(
            "session_id",
            sa.String(length=36),
            nullable=False,
            comment="One assessment for each interview",
        ),
        sa.Column(
            "summary",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="What was shown and what is open",
        ),
        sa.Column(
            "questions",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
            comment="[{turn_id, level, evidence, reason, missing}]",
        ),
        sa.Column(
            "skills",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
            comment="[{skill, level, evidence, reason}]",
        ),
        sa.Column(
            "limitations",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
            comment="What it could not judge",
        ),
        sa.Column(
            "hints_used",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Hints the interviewers gave",
        ),
        sa.Column(
            "unanswered",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Questions without an answer",
        ),
        sa.Column(
            "prompt_version",
            sa.String(length=20),
            nullable=False,
            comment="Version of the instructions",
        ),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.String(length=36), nullable=True),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["voice_session.id"],
            name=op.f("fk_interview_evaluation_session_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_interview_evaluation")),
        sa.UniqueConstraint(
            "session_id", name=op.f("uq_interview_evaluation_session_id")
        ),
        comment="Assessments of voice interviews, with evidence",
    )
    op.create_table(
        "interview_recording",
        sa.Column(
            "session_id", sa.String(length=36), nullable=False, comment="Interview"
        ),
        sa.Column("part", sa.Integer(), nullable=False, comment="1 for the first part"),
        sa.Column(
            "mode", sa.String(length=10), nullable=False, comment="audio / video"
        ),
        sa.Column(
            "provider_id",
            sa.String(length=100),
            nullable=True,
            comment="LiveKit egress ID",
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'starting'"),
            nullable=False,
            comment="starting / active / ending / complete / failed",
        ),
        sa.Column(
            "processing_status",
            sa.String(length=20),
            server_default=sa.text("'waiting'"),
            nullable=False,
            comment="waiting / ready / original / failed / deleted",
        ),
        sa.Column(
            "speaker_analysis",
            sa.String(length=20),
            server_default=sa.text("'unavailable'"),
            nullable=False,
            comment="unavailable / waiting / ready / failed",
        ),
        sa.Column(
            "original_key",
            sa.String(length=500),
            nullable=False,
            comment="File the provider wrote",
        ),
        sa.Column(
            "storage_key",
            sa.String(length=500),
            nullable=True,
            comment="File to play. Empty until it is ready",
        ),
        sa.Column(
            "file_format", sa.String(length=10), nullable=False, comment="ogg / mp4"
        ),
        sa.Column("duration_ms", sa.BigInteger(), nullable=True, comment="Length"),
        sa.Column(
            "original_size",
            sa.BigInteger(),
            nullable=True,
            comment="Bytes before it was made smaller",
        ),
        sa.Column("size", sa.BigInteger(), nullable=True, comment="Bytes of the file"),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="As reported by the provider",
        ),
        sa.Column(
            "ended_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="As reported by the provider",
        ),
        sa.Column(
            "error_code",
            sa.String(length=60),
            nullable=True,
            comment="Safe code of the last problem",
        ),
        sa.Column(
            "expires_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="The file is deleted after this",
        ),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.String(length=36), nullable=True),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
        sa.CheckConstraint(
            "mode IN ('audio', 'video')", name="ck_interview_recording_mode_allowed"
        ),
        sa.CheckConstraint(
            "processing_status IN ('waiting', 'ready', 'original', 'failed', 'deleted')",
            name="ck_interview_recording_processing_status_allowed",
        ),
        sa.CheckConstraint(
            "speaker_analysis IN ('unavailable', 'waiting', 'ready', 'failed')",
            name="ck_interview_recording_speaker_analysis_allowed",
        ),
        sa.CheckConstraint(
            "status IN ('starting', 'active', 'ending', 'complete', 'failed')",
            name="ck_interview_recording_status_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["voice_session.id"],
            name=op.f("fk_interview_recording_session_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_interview_recording")),
        sa.UniqueConstraint(
            "original_key", name=op.f("uq_interview_recording_original_key")
        ),
        sa.UniqueConstraint(
            "provider_id", name=op.f("uq_interview_recording_provider_id")
        ),
        comment="Recordings; the files are in private storage",
    )
    op.create_index(
        "ix_interview_recording_expires_at",
        "interview_recording",
        ["expires_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_interview_recording_session_id"),
        "interview_recording",
        ["session_id"],
        unique=False,
    )
    op.create_index(
        "ix_interview_recording_status_updated_at",
        "interview_recording",
        ["status", "updated_at"],
        unique=False,
    )
    op.create_index(
        "uq_interview_recording_session_id_running",
        "interview_recording",
        ["session_id"],
        unique=True,
        postgresql_where=sa.text(
            "status IN ('starting', 'active', 'ending') AND deleted_at IS NULL"
        ),
    )


def downgrade() -> None:
    """Fails instead of losing data when interviews without a campaign exist."""
    op.drop_table("interview_recording")
    op.drop_table("interview_evaluation")
    op.drop_table("interview_error")
    op.drop_table("interview_chat_message")
    op.drop_table("interview_event")
    op.drop_table("interview_transcript")
    op.drop_table("voice_session")
    op.drop_table("interview_invitation")

    op.create_table_comment(
        "interview_turn",
        "Questions and answers of an interview. No recording is kept",
        existing_comment="Questions and answers of an interview, written or by voice",
    )
    op.drop_constraint(
        "ck_interview_turn_status_allowed", "interview_turn", type_="check"
    )
    op.drop_constraint(
        "ck_interview_turn_origin_allowed", "interview_turn", type_="check"
    )
    for column in ("status", "context_ref", "agent_id", "origin", "skill_name"):
        op.drop_column("interview_turn", column)
    op.alter_column(
        "interview_turn",
        "skill_id",
        existing_type=ID,
        nullable=False,
        comment="Skill",
        existing_comment="Skill. Empty for an interview without a campaign",
    )

    op.drop_index("uq_attempt_application_id_direct_unfinished", table_name="attempt")
    op.drop_index("uq_attempt_application_id_direct_number", table_name="attempt")
    op.alter_column(
        "attempt",
        "step_id",
        existing_type=ID,
        nullable=False,
        comment="Step",
        existing_comment="Step. Empty for an interview without a campaign",
    )
