"""one active application per person, and one job per person in a campaign

A person has at most one application in progress in an organisation, from any
channel. One that is selected, rejected, withdrawn or deleted no longer counts, so
the person can apply again later. In one campaign a person applies for one job,
which is the rule the campaign flow started with (d41b7f9e2a60).

Both indexes fail if the data already breaks them. The application table was empty
when this was written.

Revision ID: c6a4e8d2f9b1
Revises: b3d9f2c7a1e5
Create Date: 2026-12-25 22:05:00.000000

"""

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision = "c6a4e8d2f9b1"
down_revision = "b3d9f2c7a1e5"
branch_labels = None
depends_on = None

ACTIVE = (
    "deleted_at IS NULL AND withdrawn_at IS NULL "
    "AND stage NOT IN ('selected', 'rejected')"
)


def upgrade() -> None:
    op.drop_index(
        "uq_application_campaign_job_id_candidate_id", table_name="application"
    )
    op.create_index(
        "uq_application_campaign_id_candidate_id",
        "application",
        ["campaign_id", "candidate_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "uq_application_active_candidate",
        "application",
        ["organisation_id", "candidate_id"],
        unique=True,
        postgresql_where=sa.text(ACTIVE),
    )


def downgrade() -> None:
    op.drop_index("uq_application_active_candidate", table_name="application")
    op.drop_index("uq_application_campaign_id_candidate_id", table_name="application")
    op.create_index(
        "uq_application_campaign_job_id_candidate_id",
        "application",
        ["campaign_job_id", "candidate_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
