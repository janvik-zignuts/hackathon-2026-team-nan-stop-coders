"""add group discussions to voice interviews

Revision ID: a7d4c1f8e362
Revises: e6f1b3d8a524
Create Date: 2026-12-26 15:00:00.000000

"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision = "a7d4c1f8e362"
down_revision = "e6f1b3d8a524"
branch_labels = None
depends_on = None

OLD_EVENT_TYPES = (
    "guardrail / system / control / integrity / language / hint / evidence"
)
NEW_EVENT_TYPES = f"{OLD_EVENT_TYPES} / discussion"


def upgrade() -> None:
    op.add_column(
        "gd_topic",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=True,
            comment="Whose it is. Empty: Verviq's, for all organisations",
        ),
    )
    op.add_column(
        "gd_topic",
        sa.Column(
            "category",
            sa.String(length=20),
            nullable=True,
            comment="business / technology / social / current_affairs / abstract",
        ),
    )
    op.create_foreign_key(
        op.f("fk_gd_topic_organisation_id_organisation"),
        "gd_topic",
        "organisation",
        ["organisation_id"],
        ["id"],
    )
    op.create_index(
        op.f("ix_gd_topic_organisation_id"), "gd_topic", ["organisation_id"]
    )
    op.create_check_constraint(
        op.f("ck_gd_topic_category_allowed"),
        "gd_topic",
        "category IN ('business', 'technology', 'social', 'current_affairs', "
        "'abstract')",
    )
    op.drop_index("uq_gd_topic_title", table_name="gd_topic")
    op.create_index(
        "uq_gd_topic_title",
        "gd_topic",
        [sa.text("coalesce(organisation_id, '')"), sa.text("lower(title)")],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table_comment(
        "gd_topic",
        "Group discussion topics of Verviq and of organisations",
        existing_comment="Group discussion topics, shared by all organisations",
    )
    op.add_column(
        "interview_invitation",
        sa.Column(
            "group_discussion",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
            comment="Setup of the group discussion with its topic, copied when it was "
            "sent",
        ),
    )
    op.add_column(
        "interview_transcript",
        sa.Column(
            "speaker_id",
            sa.String(length=36),
            nullable=True,
            comment="Person of the plan who spoke. Empty: candidate",
        ),
    )
    op.add_column(
        "interview_transcript",
        sa.Column(
            "interrupted_by",
            sa.String(length=36),
            nullable=True,
            comment="candidate, or the person of the plan who cut in",
        ),
    )
    op.add_column(
        "voice_session",
        sa.Column(
            "discussion_summary",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
            comment="Facts of the group discussion: speaking time, points. Never a "
            "mark",
        ),
    )
    op.alter_column(
        "interview_event",
        "type",
        existing_type=sa.String(length=20),
        existing_nullable=False,
        comment=NEW_EVENT_TYPES,
        existing_comment=OLD_EVENT_TYPES,
    )


def downgrade() -> None:
    """Discussion setups and summaries are lost."""
    op.alter_column(
        "interview_event",
        "type",
        existing_type=sa.String(length=20),
        existing_nullable=False,
        comment=OLD_EVENT_TYPES,
        existing_comment=NEW_EVENT_TYPES,
    )
    op.drop_column("voice_session", "discussion_summary")
    op.drop_column("interview_transcript", "interrupted_by")
    op.drop_column("interview_transcript", "speaker_id")
    op.drop_column("interview_invitation", "group_discussion")
    # Without the owner, every organisation would see these private topics
    op.execute(
        "UPDATE gd_topic SET deleted_at = now() "
        "WHERE organisation_id IS NOT NULL AND deleted_at IS NULL"
    )
    op.create_table_comment(
        "gd_topic",
        "Group discussion topics, shared by all organisations",
        existing_comment="Group discussion topics of Verviq and of organisations",
    )
    op.drop_index("uq_gd_topic_title", table_name="gd_topic")
    op.create_index(
        "uq_gd_topic_title",
        "gd_topic",
        [sa.text("lower(title)")],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.drop_constraint(op.f("ck_gd_topic_category_allowed"), "gd_topic", type_="check")
    op.drop_index(op.f("ix_gd_topic_organisation_id"), table_name="gd_topic")
    op.drop_constraint(
        op.f("fk_gd_topic_organisation_id_organisation"),
        "gd_topic",
        type_="foreignkey",
    )
    op.drop_column("gd_topic", "category")
    op.drop_column("gd_topic", "organisation_id")
