"""add question settings, report review and direct interviews

Revision ID: c4d9e2a6f135
Revises: a7e3c5d91b48
Create Date: 2026-12-26 01:00:00.000000

"""

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision = "c4d9e2a6f135"
down_revision = "a7e3c5d91b48"
branch_labels = None
depends_on = None

TYPE_CHECK = "ck_application_type_matches_campaign"
OLD_TYPE_RULE = (
    "(type = 'NORMAL' AND campaign_job_id IS NULL AND campaign_id IS NULL) OR "
    "(type = 'CAMPAIGN' AND campaign_job_id IS NOT NULL AND campaign_id IS NOT NULL)"
)
NEW_TYPE_RULE = (
    "(type = 'NORMAL' AND campaign_job_id IS NULL AND campaign_id IS NULL) OR "
    "(type IN ('NORMAL', 'CAMPAIGN') AND campaign_job_id IS NOT NULL "
    "AND campaign_id IS NOT NULL)"
)
# (column, new comment, old comment)
COMMENTS = (
    (
        "campaign_job_id",
        "Job of the campaign. NORMAL: empty until an interview is prepared",
        "Job of the campaign. Empty for NORMAL",
    ),
    (
        "campaign_id",
        "Campaign of `campaign_job_id`, kept here for lists",
        "Campaign of `campaign_job_id`, kept here for lists. Empty for NORMAL",
    ),
)


def upgrade() -> None:
    op.add_column(
        "interview_question",
        sa.Column(
            "difficulty",
            sa.String(length=20),
            server_default=sa.text("'medium'"),
            nullable=False,
            comment="easy / medium / hard",
        ),
    )
    op.add_column(
        "interview_question",
        sa.Column(
            "answer_seconds",
            sa.Integer(),
            nullable=True,
            comment="After this time no follow-up is asked. Empty: standard",
        ),
    )
    op.create_check_constraint(
        op.f("ck_interview_question_difficulty_allowed"),
        "interview_question",
        "difficulty IN ('easy', 'medium', 'hard')",
    )
    op.create_check_constraint(
        op.f("ck_interview_question_answer_seconds"),
        "interview_question",
        "answer_seconds BETWEEN 30 AND 300",
    )

    op.add_column(
        "campaign",
        sa.Column(
            "is_direct",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="True: only holds the interview of people added without a campaign. "
            "Not shown in lists",
        ),
    )
    op.drop_constraint(op.f(TYPE_CHECK), "application", type_="check")
    op.create_check_constraint(op.f(TYPE_CHECK), "application", NEW_TYPE_RULE)
    for column, new, old in COMMENTS:
        op.alter_column(
            "application",
            column,
            existing_type=sa.String(length=36),
            existing_nullable=True,
            comment=new,
            existing_comment=old,
        )

    op.add_column(
        "application",
        sa.Column(
            "reviewed_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="A person read the report. Not a decision",
        ),
    )
    op.add_column(
        "application",
        sa.Column(
            "reviewed_by", sa.String(length=36), nullable=True, comment="Who read it"
        ),
    )
    op.create_foreign_key(
        op.f("fk_application_reviewed_by"),
        "application",
        "app_user",
        ["reviewed_by"],
        ["id"],
    )
    op.create_index(op.f("ix_application_reviewed_by"), "application", ["reviewed_by"])


def downgrade() -> None:
    """Stops when a person without a campaign already has an interview."""
    op.drop_constraint(op.f(TYPE_CHECK), "application", type_="check")
    op.create_check_constraint(op.f(TYPE_CHECK), "application", OLD_TYPE_RULE)
    for column, new, old in COMMENTS:
        op.alter_column(
            "application",
            column,
            existing_type=sa.String(length=36),
            existing_nullable=True,
            comment=old,
            existing_comment=new,
        )
    # Their indexes and checks go with them
    for table, columns in (
        ("application", ("reviewed_by", "reviewed_at")),
        ("campaign", ("is_direct",)),
        ("interview_question", ("answer_seconds", "difficulty")),
    ):
        for column in columns:
            op.drop_column(table, column)
