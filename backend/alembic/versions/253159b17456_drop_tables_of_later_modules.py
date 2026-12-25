"""drop tables of later modules

Revision ID: 253159b17456
Revises: 40bdfa6f2272
Create Date: 2026-12-25 11:50:46.266987

The first version of a5e96b0c2bfa created every Phase 1 table. It now creates only
the Module 1 tables, so this removes the others from a database that already has
them. On a new database it changes nothing.

"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "253159b17456"
down_revision = "40bdfa6f2272"
branch_labels = None
depends_on = None

LATER_TABLES = (
    "ai_interviewer",
    "ai_usage_event",
    "answer",
    "answer_score",
    "application",
    "application_stage_event",
    "assessment",
    "assessment_template",
    "attempt_question",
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
    "notice_acknowledgement",
    "organisation_plan",
    "payment",
    "plan",
    "question",
    "report",
    "report_evidence",
    "report_skill_score",
    "resume_match",
    "round_attempt",
    "round_interviewer",
    "rubric",
    "rubric_criterion",
    "setup_draft",
)


def upgrade() -> None:
    op.execute("ALTER TABLE organisation DROP COLUMN IF EXISTS logo_file_id")
    # One statement and no CASCADE: tables that link to each other go together,
    # and it stops if anything outside this list still depends on them
    op.execute(f"DROP TABLE IF EXISTS {', '.join(LATER_TABLES)}")


def downgrade() -> None:
    # Nothing to restore: each module adds its own tables in a later migration
    pass
