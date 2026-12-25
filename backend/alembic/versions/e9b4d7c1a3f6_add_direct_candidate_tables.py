"""add resume readings and the profile of people added without a campaign

Revision ID: e9b4d7c1a3f6
Revises: d8f3b6a2c4e7
Create Date: 2026-12-25 23:30:00.000000

"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision = "e9b4d7c1a3f6"
down_revision = "d8f3b6a2c4e7"
branch_labels = None
depends_on = None


def _audit_columns() -> list[sa.Column]:
    return [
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
    ]


def upgrade() -> None:
    op.create_table(
        "resume_reading",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column(
            "file_id", sa.String(length=36), nullable=False, comment="The stored resume"
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'waiting'"),
            nullable=False,
            comment="waiting / ready / unreadable / failed",
        ),
        sa.Column(
            "text_content",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Text of the file, reused for the skill match. Empty when scanned",
        ),
        sa.Column(
            "fields",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
            comment="What was read: name, email, phone, city, experience, role, "
            "company, links and skills",
        ),
        sa.Column(
            "is_simulated",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="Read without AI, in demo mode",
        ),
        sa.Column(
            "application_id",
            sa.String(length=36),
            nullable=True,
            comment="The person added with this resume. Empty until then",
        ),
        *_audit_columns(),
        sa.CheckConstraint(
            "status IN ('waiting', 'ready', 'unreadable', 'failed')",
            name="ck_resume_reading_status_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name="fk_resume_reading_organisation_id",
        ),
        sa.ForeignKeyConstraint(
            ["file_id"], ["file_asset.id"], name="fk_resume_reading_file_id"
        ),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["application.id"],
            name="fk_resume_reading_application_id",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_resume_reading"),
        comment="Resumes read by AI before the person is added",
    )
    op.create_index(
        "ix_resume_reading_organisation_id", "resume_reading", ["organisation_id"]
    )
    op.create_index(
        "uq_resume_reading_application_id",
        "resume_reading",
        ["application_id"],
        unique=True,
        postgresql_where=sa.text("application_id IS NOT NULL AND deleted_at IS NULL"),
    )

    op.create_table(
        "application_profile",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column(
            "application_id",
            sa.String(length=36),
            nullable=False,
            comment="Application",
        ),
        sa.Column(
            "current_job_title",
            sa.String(length=200),
            server_default=sa.text("''"),
            nullable=False,
            comment="Latest job title",
        ),
        sa.Column(
            "current_company",
            sa.String(length=200),
            server_default=sa.text("''"),
            nullable=False,
            comment="Latest employer",
        ),
        sa.Column(
            "experience_band",
            sa.String(length=20),
            nullable=True,
            comment="under_1 / 1_to_2 / 2_to_4 / 5_plus",
        ),
        sa.Column(
            "notice_period",
            sa.String(length=20),
            nullable=True,
            comment="When they can start: now / 15_days / ... / 90_days",
        ),
        sa.Column(
            "found_via",
            sa.String(length=30),
            nullable=True,
            comment="job_site / referral / campus / company_website / agency",
        ),
        sa.Column(
            "linkedin_url",
            sa.String(length=500),
            server_default=sa.text("''"),
            nullable=False,
            comment="LinkedIn profile",
        ),
        sa.Column(
            "portfolio_url",
            sa.String(length=500),
            server_default=sa.text("''"),
            nullable=False,
            comment="Portfolio or other link",
        ),
        sa.Column(
            "skills",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
            comment="[{name, from_resume}]. from_resume false: added by HR",
        ),
        sa.Column(
            "team_note",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Private to the team. Never shown to the candidate",
        ),
        sa.Column(
            "consent_confirmed_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When HR confirmed that the person agreed to share their details",
        ),
        sa.Column(
            "consent_confirmed_by",
            sa.String(length=36),
            nullable=True,
            comment="Who confirmed it",
        ),
        *_audit_columns(),
        sa.CheckConstraint(
            "experience_band IN ('under_1', '1_to_2', '2_to_4', '5_plus')",
            name="ck_application_profile_experience_band_allowed",
        ),
        sa.CheckConstraint(
            "notice_period IN ('now', '15_days', '30_days', '60_days', '90_days')",
            name="ck_application_profile_notice_period_allowed",
        ),
        sa.CheckConstraint(
            "found_via IN ('job_site', 'referral', 'campus', 'company_website', "
            "'agency')",
            name="ck_application_profile_found_via_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name="fk_application_profile_organisation_id",
        ),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["application.id"],
            name="fk_application_profile_application_id",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_application_profile"),
        comment="Extra details of people added without a campaign",
    )
    op.create_index(
        "uq_application_profile_application_id",
        "application_profile",
        ["application_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )


def downgrade() -> None:
    op.drop_index(
        "uq_application_profile_application_id", table_name="application_profile"
    )
    op.drop_table("application_profile")
    op.drop_index("uq_resume_reading_application_id", table_name="resume_reading")
    op.drop_index("ix_resume_reading_organisation_id", table_name="resume_reading")
    op.drop_table("resume_reading")
