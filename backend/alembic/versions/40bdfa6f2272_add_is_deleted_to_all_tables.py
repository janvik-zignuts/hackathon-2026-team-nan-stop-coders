"""add is_deleted to all tables

Revision ID: 40bdfa6f2272
Revises: a5e96b0c2bfa
Create Date: 2026-12-25 11:31:55.568356

"""

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "40bdfa6f2272"
down_revision = "a5e96b0c2bfa"
branch_labels = None
depends_on = None

TABLES = (
    "access_module",
    "ai_interviewer",
    "ai_usage_event",
    "answer",
    "answer_score",
    "app_user",
    "application",
    "application_stage_event",
    "assessment",
    "assessment_template",
    "attempt_question",
    "audit_event",
    "background_job",
    "campaign",
    "campaign_round",
    "candidate",
    "candidate_access_token",
    "credit_transaction",
    "credit_wallet",
    "decision",
    "file_asset",
    "gd_criterion_score",
    "gd_participant",
    "gd_topic",
    "gd_turn",
    "group_discussion",
    "interview_session",
    "interview_turn",
    "job_requirement",
    "job_skill",
    "membership",
    "membership_module",
    "membership_role",
    "notice_acknowledgement",
    "organisation",
    "organisation_module",
    "organisation_plan",
    "organisation_role",
    "organisation_settings",
    "organisation_status_event",
    "payment",
    "permission",
    "plan",
    "question",
    "report",
    "report_evidence",
    "report_skill_score",
    "resume_match",
    "role_permission",
    "round_attempt",
    "round_interviewer",
    "rubric",
    "rubric_criterion",
    "setup_draft",
    "team_invite",
    "user_session",
)


def upgrade() -> None:
    for table in TABLES:
        op.add_column(
            table,
            sa.Column(
                "is_deleted",
                sa.Boolean(),
                sa.Computed("deleted_at IS NOT NULL", persisted=True),
                nullable=False,
                comment="Set by the database from deleted_at; never write to it",
            ),
        )


def downgrade() -> None:
    for table in reversed(TABLES):
        op.drop_column(table, "is_deleted")
