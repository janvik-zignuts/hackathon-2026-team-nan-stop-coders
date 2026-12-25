"""create interview tables

Revision ID: c3d9a1f47b26
Revises: 7c1e4b92d6af
Create Date: 2026-12-25 13:17:43.519044

"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision = "c3d9a1f47b26"
down_revision = "7c1e4b92d6af"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "interview",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="The organisation",
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'scheduled'"),
            nullable=False,
            comment="scheduled / live / completed / failed",
        ),
        sa.Column(
            "live_plan",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
            comment="What the voice agent reads; empty until the plan is built. No answer keys",
        ),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When the agent first read the plan",
        ),
        sa.Column(
            "ended_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When the call ended",
        ),
        sa.Column(
            "end_reason",
            sa.String(length=20),
            nullable=True,
            comment="completed / time_up / abusive / candidate_left / candidate_paused / candidate_ended / error",
        ),
        sa.Column(
            "latency_summary",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
            comment="How fast the agent answered, in milliseconds",
        ),
        sa.Column(
            "template_id",
            sa.String(length=36),
            nullable=True,
            comment="Interview template",
        ),
        sa.Column(
            "template_version",
            sa.Integer(),
            nullable=True,
            comment="Template version used",
        ),
        sa.Column(
            "template_snapshot",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
            comment="Template at the time; never sent to the agent",
        ),
        sa.Column(
            "resume_doc_id",
            sa.String(length=36),
            nullable=True,
            comment="Candidate's resume",
        ),
        sa.Column("jd_text", sa.Text(), nullable=True, comment="Job description"),
        sa.Column(
            "candidate_name", sa.String(length=200), nullable=True, comment="Full name"
        ),
        sa.Column(
            "candidate_email",
            sa.String(length=200),
            nullable=True,
            comment="Never sent to the agent",
        ),
        sa.Column(
            "link_token_hash",
            sa.String(length=200),
            nullable=True,
            comment="Hash of the candidate link's token",
        ),
        sa.Column(
            "link_expires_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Candidate link stops working after this",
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
            "end_reason IN ('completed', 'time_up', 'abusive', 'candidate_left', 'candidate_paused', 'candidate_ended', 'error')",
            name="ck_interview_end_reason_allowed",
        ),
        sa.CheckConstraint(
            "status IN ('scheduled', 'live', 'completed', 'failed')",
            name="ck_interview_status_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_interview_organisation_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_interview")),
        sa.UniqueConstraint(
            "link_token_hash", name=op.f("uq_interview_link_token_hash")
        ),
        comment="Live interviews, one row for each candidate call",
    )
    op.create_index(
        "ix_interview_organisation_id_status",
        "interview",
        ["organisation_id", "status"],
        unique=False,
    )
    op.create_index(
        "ix_interview_status_ended_at",
        "interview",
        ["status", "ended_at"],
        unique=False,
    )
    op.create_table(
        "interview_event",
        sa.Column(
            "interview_id",
            sa.String(length=36),
            nullable=False,
            comment="The interview",
        ),
        sa.Column(
            "type", sa.String(length=20), nullable=False, comment="guardrail / system"
        ),
        sa.Column(
            "category", sa.Text(), nullable=False, comment="Such as plan_invalid"
        ),
        sa.Column("detail", sa.Text(), nullable=False, comment="Short explanation"),
        sa.Column(
            "at", sa.DateTime(timezone=True), nullable=False, comment="When it happened"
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
            "type IN ('guardrail', 'system')", name="ck_interview_event_type_allowed"
        ),
        sa.ForeignKeyConstraint(
            ["interview_id"],
            ["interview.id"],
            name=op.f("fk_interview_event_interview_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_interview_event")),
        comment="Guardrail and system events of an interview",
    )
    op.create_index(
        "ix_interview_event_interview_id_at",
        "interview_event",
        ["interview_id", "at"],
        unique=False,
    )
    op.create_table(
        "interview_plan_item",
        sa.Column(
            "interview_id",
            sa.String(length=36),
            nullable=False,
            comment="The interview",
        ),
        sa.Column(
            "plan_item_id",
            sa.String(length=36),
            nullable=False,
            comment="The item's ID in the live plan",
        ),
        sa.Column(
            "round_id",
            sa.String(length=36),
            nullable=False,
            comment="The item's round in the live plan",
        ),
        sa.Column("ord", sa.Integer(), nullable=False, comment="Position in the round"),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'pending'"),
            nullable=False,
            comment="pending / asked / skipped",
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
            "status IN ('pending', 'asked', 'skipped')",
            name="ck_interview_plan_item_status_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["interview_id"],
            ["interview.id"],
            name=op.f("fk_interview_plan_item_interview_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_interview_plan_item")),
        sa.UniqueConstraint(
            "interview_id",
            "plan_item_id",
            name="uq_interview_plan_item_interview_id_plan_item_id",
        ),
        comment="Which planned questions were asked; created when a call starts",
    )
    op.create_table(
        "transcript_turn",
        sa.Column(
            "interview_id",
            sa.String(length=36),
            nullable=False,
            comment="The interview",
        ),
        sa.Column("seq", sa.Integer(), nullable=False, comment="Order in the call"),
        sa.Column(
            "speaker", sa.String(length=20), nullable=False, comment="candidate / agent"
        ),
        sa.Column(
            "agent_id",
            sa.String(length=36),
            nullable=True,
            comment="Interviewer in the live plan",
        ),
        sa.Column("text", sa.Text(), nullable=False, comment="What was said"),
        sa.Column(
            "interrupted",
            sa.Boolean(),
            nullable=False,
            comment="The candidate spoke over the agent; text is what was heard",
        ),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=False,
            comment="Start of speech",
        ),
        sa.Column(
            "ended_at",
            sa.DateTime(timezone=True),
            nullable=False,
            comment="End of speech",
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
            name="ck_transcript_turn_speaker_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["interview_id"],
            ["interview.id"],
            name=op.f("fk_transcript_turn_interview_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_transcript_turn")),
        comment="Everything that was said in a call",
    )
    op.create_index(
        "ix_transcript_turn_interview_id_seq",
        "transcript_turn",
        ["interview_id", "seq"],
        unique=False,
    )
    op.create_table(
        "interview_question",
        sa.Column(
            "interview_id",
            sa.String(length=36),
            nullable=False,
            comment="The interview",
        ),
        sa.Column(
            "round_id",
            sa.String(length=36),
            nullable=False,
            comment="Round in the live plan",
        ),
        sa.Column(
            "agent_id",
            sa.String(length=36),
            nullable=False,
            comment="Interviewer in the live plan who asked it",
        ),
        sa.Column(
            "plan_item_id",
            sa.String(length=36),
            nullable=True,
            comment="Planned item; empty for live questions",
        ),
        sa.Column(
            "parent_question_id",
            sa.String(length=36),
            nullable=True,
            comment="Question that this one follows up on",
        ),
        sa.Column(
            "source",
            sa.String(length=20),
            nullable=False,
            comment="bank / resume / jd / follow_up / probe",
        ),
        sa.Column("text", sa.Text(), nullable=False, comment="The question as asked"),
        sa.Column("skill", sa.Text(), nullable=True, comment="Skill it checks"),
        sa.Column(
            "difficulty",
            sa.String(length=20),
            nullable=True,
            comment="easy / medium / hard",
        ),
        sa.Column(
            "asked_at",
            sa.DateTime(timezone=True),
            nullable=False,
            comment="When it was asked",
        ),
        sa.Column(
            "answer_text",
            sa.Text(),
            nullable=True,
            comment="Full answer; empty (null) while not answered",
        ),
        sa.Column(
            "answered_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="End of the last part of the answer",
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
            "difficulty IN ('easy', 'medium', 'hard')",
            name="ck_interview_question_difficulty_allowed",
        ),
        sa.CheckConstraint(
            "source IN ('bank', 'resume', 'jd', 'follow_up', 'probe')",
            name="ck_interview_question_source_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["interview_id", "plan_item_id"],
            ["interview_plan_item.interview_id", "interview_plan_item.plan_item_id"],
            name="fk_interview_question_plan_item_id",
        ),
        sa.ForeignKeyConstraint(
            ["interview_id"],
            ["interview.id"],
            name=op.f("fk_interview_question_interview_id"),
        ),
        sa.ForeignKeyConstraint(
            ["parent_question_id", "interview_id"],
            ["interview_question.id", "interview_question.interview_id"],
            name="fk_interview_question_parent_question_id",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_interview_question")),
        sa.UniqueConstraint(
            "id", "interview_id", name="uq_interview_question_id_interview_id"
        ),
        comment="Questions and answers of a call; used for scoring",
    )
    op.create_index(
        "ix_interview_question_interview_id_asked_at",
        "interview_question",
        ["interview_id", "asked_at"],
        unique=False,
    )
    op.create_index(
        "ix_interview_question_interview_id_plan_item_id",
        "interview_question",
        ["interview_id", "plan_item_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_interview_question_parent_question_id"),
        "interview_question",
        ["parent_question_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_interview_question_parent_question_id"),
        table_name="interview_question",
    )
    op.drop_index(
        "ix_interview_question_interview_id_plan_item_id",
        table_name="interview_question",
    )
    op.drop_index(
        "ix_interview_question_interview_id_asked_at", table_name="interview_question"
    )
    op.drop_table("interview_question")
    op.drop_index("ix_transcript_turn_interview_id_seq", table_name="transcript_turn")
    op.drop_table("transcript_turn")
    op.drop_table("interview_plan_item")
    op.drop_index("ix_interview_event_interview_id_at", table_name="interview_event")
    op.drop_table("interview_event")
    op.drop_index("ix_interview_status_ended_at", table_name="interview")
    op.drop_index("ix_interview_organisation_id_status", table_name="interview")
    op.drop_table("interview")
