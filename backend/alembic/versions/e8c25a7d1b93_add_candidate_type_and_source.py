"""add type and source to candidate

Revision ID: e8c25a7d1b93
Revises: d41b7f9e2a60
Create Date: 2026-12-25 19:00:00.000000

"""

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision = "e8c25a7d1b93"
down_revision = "d41b7f9e2a60"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Everyone added before this came through a campaign
    op.add_column(
        "candidate",
        sa.Column(
            "type",
            sa.String(length=20),
            server_default=sa.text("'campaign'"),
            nullable=False,
            comment="direct / campaign. How the person was first added. It never "
            "changes",
        ),
    )
    op.add_column(
        "candidate",
        sa.Column(
            "source",
            sa.String(length=20),
            nullable=True,
            comment="job_site / referral / campus / company_website / "
            "recruitment_agency / other. Where the person first came from. Empty when not "
            "known",
        ),
    )
    op.create_check_constraint(
        "ck_candidate_type_allowed", "candidate", "type IN ('direct', 'campaign')"
    )
    op.create_check_constraint(
        "ck_candidate_source_allowed",
        "candidate",
        "source IN ('job_site', 'referral', 'campus', 'company_website', 'recruitment_agency', "
        "'other')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_candidate_source_allowed", "candidate", type_="check")
    op.drop_constraint("ck_candidate_type_allowed", "candidate", type_="check")
    op.drop_column("candidate", "source")
    op.drop_column("candidate", "type")
