"""add proctoring and live view

Revision ID: d4b9e2c7f613
Revises: c3f7a9d1e524
Create Date: 2026-12-26 02:49:22.423930

"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision = "d4b9e2c7f613"
down_revision = "c3f7a9d1e524"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "interview_viewing",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column(
            "session_id", sa.String(length=36), nullable=False, comment="Interview"
        ),
        sa.Column(
            "user_id", sa.String(length=36), nullable=False, comment="Who watched"
        ),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=False,
            comment="When they opened it",
        ),
        sa.Column(
            "last_seen_at",
            sa.DateTime(timezone=True),
            nullable=False,
            comment="Latest sign that they still watch",
        ),
        sa.Column(
            "ended_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Empty while they watch",
        ),
        sa.Column(
            "end_reason",
            sa.String(length=20),
            nullable=True,
            comment="left / timed_out / interview_ended / no_permission / replaced",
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
            "end_reason IN ('left', 'timed_out', 'interview_ended', 'no_permission', 'replaced')",
            name="ck_interview_viewing_end_reason_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_interview_viewing_organisation_id"),
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["voice_session.id"],
            name=op.f("fk_interview_viewing_session_id"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["app_user.id"], name=op.f("fk_interview_viewing_user_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_interview_viewing")),
        comment="Who watched a live interview, from when to when",
    )
    op.create_index(
        op.f("ix_interview_viewing_organisation_id"),
        "interview_viewing",
        ["organisation_id"],
        unique=False,
    )
    op.create_index(
        "ix_interview_viewing_session_id_ended_at",
        "interview_viewing",
        ["session_id", "ended_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_interview_viewing_user_id"),
        "interview_viewing",
        ["user_id"],
        unique=False,
    )
    op.create_table(
        "proctoring_session",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column(
            "session_id", sa.String(length=36), nullable=False, comment="Interview"
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'waiting'"),
            nullable=False,
            comment="waiting / scanning / live / finished / not_agreed / excused / unavailable",
        ),
        sa.Column(
            "settings",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            comment="What is checked, copied when the interview started",
        ),
        sa.Column(
            "modes",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
            comment="Which ones ran: scan, live",
        ),
        sa.Column(
            "worker_id",
            sa.String(length=120),
            nullable=True,
            comment="Latest process that watched",
        ),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When a proctor first joined",
        ),
        sa.Column(
            "ended_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When the checks ended",
        ),
        sa.Column(
            "last_seen_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Latest news of the proctor",
        ),
        sa.Column(
            "frames",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Pictures it looked at",
        ),
        sa.Column(
            "average_ms", sa.Integer(), nullable=True, comment="Time for one picture"
        ),
        sa.Column(
            "camera_off_ms",
            sa.BigInteger(),
            server_default=sa.text("0"),
            nullable=False,
            comment="How long the camera was off",
        ),
        sa.Column(
            "scan_result",
            postgresql.JSONB(none_as_null=True, astext_type=sa.Text()),
            nullable=True,
            comment="{status, issues}. Status: passed / issues_found / skipped",
        ),
        sa.Column(
            "scan_due_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="The interviewer comes at this time, even when the scan is not "
            "finished",
        ),
        sa.Column(
            "agent_sent_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When the interviewer was sent after the scan. Whoever sets it, sends",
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
            "status IN ('waiting', 'scanning', 'live', 'finished', 'not_agreed', 'excused', 'unavailable')",
            name="ck_proctoring_session_status_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_proctoring_session_organisation_id"),
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["voice_session.id"],
            name=op.f("fk_proctoring_session_session_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_proctoring_session")),
        sa.UniqueConstraint(
            "session_id", name=op.f("uq_proctoring_session_session_id")
        ),
        comment="Camera checks of voice interviews",
    )
    op.create_index(
        op.f("ix_proctoring_session_organisation_id"),
        "proctoring_session",
        ["organisation_id"],
        unique=False,
    )
    op.create_table(
        "proctoring_event",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column(
            "session_id", sa.String(length=36), nullable=False, comment="Interview"
        ),
        sa.Column(
            "proctoring_session_id",
            sa.String(length=36),
            nullable=False,
            comment="Camera checks it belongs to",
        ),
        sa.Column(
            "type",
            sa.String(length=40),
            nullable=False,
            comment="What was noticed, such as no_face_detected",
        ),
        sa.Column(
            "severity",
            sa.String(length=10),
            nullable=False,
            comment="info / warning / critical",
        ),
        sa.Column("mode", sa.String(length=10), nullable=False, comment="scan / live"),
        sa.Column(
            "occurred_at",
            sa.DateTime(timezone=True),
            nullable=False,
            comment="When it was noticed",
        ),
        sa.Column(
            "episode_id",
            sa.String(length=36),
            nullable=True,
            comment="Same for the warning and the critical note of one go",
        ),
        sa.Column(
            "duration_ms",
            sa.Integer(),
            nullable=True,
            comment="How long it had lasted at that moment",
        ),
        sa.Column(
            "details",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
            comment="Counts, labels, scores, direction, confidence",
        ),
        sa.Column(
            "evidence_key",
            sa.String(length=500),
            nullable=True,
            comment="Picture in private storage",
        ),
        sa.Column(
            "evidence_status",
            sa.String(length=10),
            server_default=sa.text("'none'"),
            nullable=False,
            comment="none / pending / uploaded / lost / deleted",
        ),
        sa.Column(
            "expires_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="The picture is deleted after this",
        ),
        sa.Column(
            "review_status",
            sa.String(length=12),
            server_default=sa.text("'unreviewed'"),
            nullable=False,
            comment="unreviewed / confirmed / dismissed, set by a person",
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
            "evidence_status IN ('none', 'pending', 'uploaded', 'lost', 'deleted')",
            name="ck_proctoring_event_evidence_status_allowed",
        ),
        sa.CheckConstraint(
            "mode IN ('scan', 'live')", name="ck_proctoring_event_mode_allowed"
        ),
        sa.CheckConstraint(
            "review_status IN ('unreviewed', 'confirmed', 'dismissed')",
            name="ck_proctoring_event_review_status_allowed",
        ),
        sa.CheckConstraint(
            "severity IN ('info', 'warning', 'critical')",
            name="ck_proctoring_event_severity_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_proctoring_event_organisation_id"),
        ),
        sa.ForeignKeyConstraint(
            ["proctoring_session_id"],
            ["proctoring_session.id"],
            name=op.f("fk_proctoring_event_proctoring_session_id"),
        ),
        sa.ForeignKeyConstraint(
            ["reviewed_by"],
            ["app_user.id"],
            name=op.f("fk_proctoring_event_reviewed_by"),
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["voice_session.id"],
            name=op.f("fk_proctoring_event_session_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_proctoring_event")),
        sa.UniqueConstraint(
            "evidence_key", name=op.f("uq_proctoring_event_evidence_key")
        ),
        comment="What the camera checks noticed",
    )
    op.create_index(
        "ix_proctoring_event_evidence_status_expires_at",
        "proctoring_event",
        ["evidence_status", "expires_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_proctoring_event_organisation_id"),
        "proctoring_event",
        ["organisation_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_proctoring_event_proctoring_session_id"),
        "proctoring_event",
        ["proctoring_session_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_proctoring_event_reviewed_by"),
        "proctoring_event",
        ["reviewed_by"],
        unique=False,
    )
    op.create_index(
        "ix_proctoring_event_session_id_occurred_at",
        "proctoring_event",
        ["session_id", "occurred_at"],
        unique=False,
    )
    op.add_column(
        "interview_invitation",
        sa.Column(
            "proctoring",
            postgresql.JSONB(none_as_null=True, astext_type=sa.Text()),
            nullable=True,
            comment="{is_enabled, settings} of the camera checks, copied when it was sent",
        ),
    )
    op.add_column(
        "interview_invitation",
        sa.Column(
            "consent_proctoring",
            sa.Boolean(),
            nullable=True,
            comment="Their answer about camera checks. Empty: not asked",
        ),
    )


def downgrade() -> None:
    op.drop_column("interview_invitation", "consent_proctoring")
    op.drop_column("interview_invitation", "proctoring")
    op.drop_index(
        "ix_proctoring_event_session_id_occurred_at", table_name="proctoring_event"
    )
    op.drop_index(
        op.f("ix_proctoring_event_reviewed_by"), table_name="proctoring_event"
    )
    op.drop_index(
        op.f("ix_proctoring_event_proctoring_session_id"), table_name="proctoring_event"
    )
    op.drop_index(
        op.f("ix_proctoring_event_organisation_id"), table_name="proctoring_event"
    )
    op.drop_index(
        "ix_proctoring_event_evidence_status_expires_at", table_name="proctoring_event"
    )
    op.drop_table("proctoring_event")
    op.drop_index(
        op.f("ix_proctoring_session_organisation_id"), table_name="proctoring_session"
    )
    op.drop_table("proctoring_session")
    op.drop_index(op.f("ix_interview_viewing_user_id"), table_name="interview_viewing")
    op.drop_index(
        "ix_interview_viewing_session_id_ended_at", table_name="interview_viewing"
    )
    op.drop_index(
        op.f("ix_interview_viewing_organisation_id"), table_name="interview_viewing"
    )
    op.drop_table("interview_viewing")
