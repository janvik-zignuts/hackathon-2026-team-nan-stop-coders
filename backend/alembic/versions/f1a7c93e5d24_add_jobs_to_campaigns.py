"""add jobs, link them to campaigns, and link applications to a job

Every campaign gets one job with its name, description and openings, and its
applications are linked to that job. Type and source get their final values.

The downgrade only works while every campaign has at most one job.

Revision ID: f1a7c93e5d24
Revises: e8c25a7d1b93
Create Date: 2026-12-25 21:00:00.000000

"""

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision = "f1a7c93e5d24"
down_revision = "e8c25a7d1b93"
branch_labels = None
depends_on = None

SOURCES = (
    "source IN ('HR_MANUAL', 'PUBLIC_LINK', 'CSV_IMPORT', 'REFERRAL', 'LINKEDIN', "
    "'JOB_PORTAL', 'ATS_IMPORT', 'OTHER')"
)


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
    _create_tables()
    _change_campaign()
    _change_candidate()
    _change_application()


def _create_tables() -> None:
    op.create_table(
        "job",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column(
            "title",
            sa.String(length=255),
            server_default=sa.text("''"),
            nullable=False,
            comment="Empty only while a draft",
        ),
        sa.Column(
            "description",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Plain text, never shown as HTML",
        ),
        sa.Column(
            "department",
            sa.String(length=100),
            server_default=sa.text("''"),
            nullable=False,
            comment="Department",
        ),
        sa.Column(
            "employment_type",
            sa.String(length=30),
            nullable=True,
            comment="full_time / part_time / contract / internship",
        ),
        sa.Column(
            "experience_min",
            sa.Numeric(precision=4, scale=1),
            nullable=True,
            comment="Fewest years of experience",
        ),
        sa.Column(
            "experience_max",
            sa.Numeric(precision=4, scale=1),
            nullable=True,
            comment="Most years of experience",
        ),
        sa.Column(
            "openings",
            sa.Integer(),
            server_default=sa.text("1"),
            nullable=False,
            comment="How many people to hire",
        ),
        sa.Column(
            "status",
            sa.String(length=30),
            server_default=sa.text("'draft'"),
            nullable=False,
            comment="draft / active / closed",
        ),
        *_audit_columns(),
        sa.CheckConstraint(
            "employment_type IN ('full_time', 'part_time', 'contract', 'internship')",
            name="ck_job_employment_type_allowed",
        ),
        sa.CheckConstraint(
            "status IN ('draft', 'active', 'closed')", name="ck_job_status_allowed"
        ),
        sa.CheckConstraint("openings >= 1", name="ck_job_openings_positive"),
        sa.CheckConstraint("experience_min >= 0", name="ck_job_experience_min"),
        sa.CheckConstraint(
            "experience_min <= experience_max", name="ck_job_experience_order"
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"], ["organisation.id"], name="fk_job_organisation_id"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_job"),
        sa.UniqueConstraint("id", "organisation_id", name="uq_job_id_organisation_id"),
        comment="Positions a company hires for",
    )
    op.create_index(
        "ix_job_organisation_id_status", "job", ["organisation_id", "status"]
    )
    op.create_unique_constraint(
        "uq_campaign_id_organisation_id", "campaign", ["id", "organisation_id"]
    )
    op.create_table(
        "campaign_job",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column(
            "campaign_id", sa.String(length=36), nullable=False, comment="Campaign"
        ),
        sa.Column("job_id", sa.String(length=36), nullable=False, comment="Job"),
        sa.Column(
            "openings",
            sa.Integer(),
            nullable=True,
            comment="People to hire here. Empty: the openings of the job",
        ),
        sa.Column(
            "status",
            sa.String(length=30),
            server_default=sa.text("'active'"),
            nullable=False,
            comment="active / inactive. Nobody new can apply for an inactive job",
        ),
        sa.Column(
            "position",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Order on screen",
        ),
        *_audit_columns(),
        sa.CheckConstraint("openings >= 1", name="ck_campaign_job_openings_positive"),
        sa.CheckConstraint(
            "status IN ('active', 'inactive')", name="ck_campaign_job_status_allowed"
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name="fk_campaign_job_organisation_id",
        ),
        sa.ForeignKeyConstraint(
            ["campaign_id", "organisation_id"],
            ["campaign.id", "campaign.organisation_id"],
            name="fk_campaign_job_campaign_id_organisation_id",
        ),
        sa.ForeignKeyConstraint(
            ["job_id", "organisation_id"],
            ["job.id", "job.organisation_id"],
            name="fk_campaign_job_job_id_organisation_id",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_campaign_job"),
        sa.UniqueConstraint(
            "id",
            "campaign_id",
            "job_id",
            "organisation_id",
            name="uq_campaign_job_id_campaign_id_job_id_organisation_id",
        ),
        comment="Jobs of a campaign",
    )
    op.create_index(
        "ix_campaign_job_organisation_id", "campaign_job", ["organisation_id"]
    )
    op.create_index("ix_campaign_job_job_id", "campaign_job", ["job_id"])
    op.create_index(
        "uq_campaign_job_campaign_id_job_id",
        "campaign_job",
        ["campaign_id", "job_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )


def _change_campaign() -> None:
    # The campaign's own ID is reused for its first job and for the link between them.
    # They are different tables, so this is safe and keeps the update below simple
    op.execute(
        """
        INSERT INTO job (id, organisation_id, title, description, openings, status,
                         created_at, updated_at, created_by, updated_by,
                         deleted_at, deleted_by)
        SELECT id, organisation_id, name, job_description, openings,
               CASE WHEN status = 'draft' THEN 'draft' ELSE 'active' END,
               created_at, updated_at, created_by, updated_by, deleted_at, deleted_by
        FROM campaign
        """
    )
    op.execute(
        """
        INSERT INTO campaign_job (id, organisation_id, campaign_id, job_id, openings,
                                  created_at, updated_at, created_by, updated_by,
                                  deleted_at, deleted_by)
        SELECT id, organisation_id, id, id, openings,
               created_at, updated_at, created_by, updated_by, deleted_at, deleted_by
        FROM campaign
        """
    )
    op.add_column(
        "campaign",
        sa.Column(
            "description",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="About the campaign, for the apply page. Plain text",
        ),
    )
    op.add_column(
        "campaign",
        sa.Column(
            "registration_enabled",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
            comment="False: the public link takes nobody new. The team can still add "
            "people",
        ),
    )
    op.drop_constraint("ck_campaign_openings_positive", "campaign", type_="check")
    op.drop_column("campaign", "job_description")
    op.drop_column("campaign", "openings")


def _change_candidate() -> None:
    op.drop_constraint("ck_candidate_type_allowed", "candidate", type_="check")
    op.drop_constraint("ck_candidate_source_allowed", "candidate", type_="check")
    op.execute(
        """
        UPDATE candidate SET
            type = CASE type WHEN 'direct' THEN 'NORMAL' ELSE 'CAMPAIGN' END,
            source = CASE source
                WHEN 'job_site' THEN 'JOB_PORTAL'
                WHEN 'referral' THEN 'REFERRAL'
                ELSE 'OTHER' END
        """
    )
    # Where nothing was given, the first application tells how the person came in
    op.execute(
        """
        UPDATE candidate SET source = CASE first.source
            WHEN 'upload' THEN 'CSV_IMPORT' ELSE 'PUBLIC_LINK' END
        FROM (
            SELECT DISTINCT ON (candidate_id) candidate_id, source
            FROM application ORDER BY candidate_id, created_at, id
        ) AS first
        WHERE first.candidate_id = candidate.id AND candidate.source = 'OTHER'
        """
    )
    op.alter_column(
        "candidate",
        "type",
        existing_type=sa.String(length=20),
        existing_nullable=False,
        server_default=sa.text("'CAMPAIGN'"),
        comment="NORMAL / CAMPAIGN. How the person was first added. It never changes",
    )
    op.alter_column(
        "candidate",
        "source",
        existing_type=sa.String(length=20),
        type_=sa.String(length=30),
        nullable=False,
        server_default=sa.text("'OTHER'"),
        comment="Where the person first came from. The same values as in application",
    )
    op.create_check_constraint(
        "ck_candidate_type_allowed", "candidate", "type IN ('NORMAL', 'CAMPAIGN')"
    )
    op.create_check_constraint("ck_candidate_source_allowed", "candidate", SOURCES)


def _change_application() -> None:
    op.add_column(
        "application",
        sa.Column(
            "type",
            sa.String(length=30),
            server_default=sa.text("'CAMPAIGN'"),
            nullable=False,
            comment="NORMAL / CAMPAIGN",
        ),
    )
    op.add_column(
        "application",
        sa.Column("job_id", sa.String(length=36), nullable=True, comment="Job"),
    )
    op.add_column(
        "application",
        sa.Column(
            "campaign_job_id",
            sa.String(length=36),
            nullable=True,
            comment="Job of the campaign. Empty for NORMAL",
        ),
    )
    op.add_column(
        "application",
        sa.Column(
            "assigned_to",
            sa.String(length=36),
            nullable=True,
            comment="Recruiter who looks after it",
        ),
    )
    op.drop_constraint("ck_application_source_allowed", "application", type_="check")
    op.execute(
        """
        UPDATE application SET
            job_id = campaign_id,
            campaign_job_id = campaign_id,
            source = CASE source WHEN 'upload' THEN 'CSV_IMPORT' ELSE 'PUBLIC_LINK' END
        """
    )
    op.alter_column(
        "application", "job_id", existing_type=sa.String(length=36), nullable=False
    )
    op.alter_column(
        "application",
        "campaign_id",
        existing_type=sa.String(length=36),
        nullable=True,
        comment="Campaign of `campaign_job_id`, kept here for lists. Empty for NORMAL",
        existing_comment="Campaign",
    )
    op.alter_column(
        "application",
        "source",
        existing_type=sa.String(length=20),
        type_=sa.String(length=30),
        existing_nullable=False,
        server_default=sa.text("'PUBLIC_LINK'"),
        comment="HR_MANUAL / PUBLIC_LINK / CSV_IMPORT / REFERRAL / LINKEDIN / "
        "JOB_PORTAL / ATS_IMPORT / OTHER",
    )
    op.create_table_comment(
        "application",
        "One person and one job, inside a campaign or without one",
        existing_comment="One person in one campaign",
    )
    op.create_check_constraint("ck_application_source_allowed", "application", SOURCES)
    op.create_check_constraint(
        "ck_application_type_matches_campaign",
        "application",
        "(type = 'NORMAL' AND campaign_job_id IS NULL AND campaign_id IS NULL) OR "
        "(type = 'CAMPAIGN' AND campaign_job_id IS NOT NULL "
        "AND campaign_id IS NOT NULL)",
    )
    op.create_foreign_key(
        "fk_application_assigned_to",
        "application",
        "app_user",
        ["assigned_to"],
        ["id"],
    )
    op.create_foreign_key(
        "fk_application_job_id_organisation_id",
        "application",
        "job",
        ["job_id", "organisation_id"],
        ["id", "organisation_id"],
    )
    op.create_foreign_key(
        "fk_application_campaign_job",
        "application",
        "campaign_job",
        ["campaign_job_id", "campaign_id", "job_id", "organisation_id"],
        ["id", "campaign_id", "job_id", "organisation_id"],
    )
    op.create_index("ix_application_job_id", "application", ["job_id"])
    op.create_index("ix_application_assigned_to", "application", ["assigned_to"])
    op.drop_index("uq_application_campaign_id_candidate_id", table_name="application")
    op.create_index(
        "uq_application_campaign_job_id_candidate_id",
        "application",
        ["campaign_job_id", "candidate_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )


def downgrade() -> None:
    # Stops before changing anything when the old tables cannot hold the data
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM application WHERE campaign_id IS NULL)
               OR EXISTS (SELECT 1 FROM campaign_job WHERE deleted_at IS NULL
                          GROUP BY campaign_id HAVING count(*) > 1)
            THEN
                RAISE EXCEPTION 'A campaign has several jobs, or an application has '
                    'no campaign. The old tables cannot hold this.';
            END IF;
        END $$
        """
    )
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
    op.drop_index("ix_application_assigned_to", table_name="application")
    op.drop_index("ix_application_job_id", table_name="application")
    for name in (
        "fk_application_campaign_job",
        "fk_application_job_id_organisation_id",
        "fk_application_assigned_to",
    ):
        op.drop_constraint(name, "application", type_="foreignkey")
    for name in (
        "ck_application_type_matches_campaign",
        "ck_application_source_allowed",
    ):
        op.drop_constraint(name, "application", type_="check")
    op.execute(
        """
        UPDATE application SET source =
            CASE source WHEN 'PUBLIC_LINK' THEN 'link' ELSE 'upload' END
        """
    )
    op.alter_column(
        "application",
        "source",
        existing_type=sa.String(length=30),
        type_=sa.String(length=20),
        existing_nullable=False,
        server_default=sa.text("'link'"),
        comment="link / upload",
    )
    op.create_check_constraint(
        "ck_application_source_allowed", "application", "source IN ('link', 'upload')"
    )
    op.alter_column(
        "application",
        "campaign_id",
        existing_type=sa.String(length=36),
        nullable=False,
        comment="Campaign",
    )
    op.create_table_comment("application", "One person in one campaign")
    for name in ("assigned_to", "campaign_job_id", "job_id", "type"):
        op.drop_column("application", name)

    op.drop_constraint("ck_candidate_source_allowed", "candidate", type_="check")
    op.drop_constraint("ck_candidate_type_allowed", "candidate", type_="check")
    op.alter_column(
        "candidate",
        "source",
        existing_type=sa.String(length=30),
        nullable=True,
        server_default=None,
    )
    op.execute(
        """
        UPDATE candidate SET
            type = CASE type WHEN 'NORMAL' THEN 'direct' ELSE 'campaign' END,
            source = CASE source
                WHEN 'JOB_PORTAL' THEN 'job_site'
                WHEN 'REFERRAL' THEN 'referral'
                WHEN 'OTHER' THEN 'other'
                ELSE NULL END
        """
    )
    op.alter_column(
        "candidate",
        "source",
        existing_type=sa.String(length=30),
        type_=sa.String(length=20),
        existing_nullable=True,
        comment="job_site / referral / campus / company_website / recruitment_agency / "
        "other. Where the person first came from. Empty when not known",
    )
    op.alter_column(
        "candidate",
        "type",
        existing_type=sa.String(length=20),
        existing_nullable=False,
        server_default=sa.text("'campaign'"),
        comment="direct / campaign. How the person was first added. It never changes",
    )
    op.create_check_constraint(
        "ck_candidate_type_allowed", "candidate", "type IN ('direct', 'campaign')"
    )
    op.create_check_constraint(
        "ck_candidate_source_allowed",
        "candidate",
        "source IN ('job_site', 'referral', 'campus', 'company_website', "
        "'recruitment_agency', 'other')",
    )

    op.add_column(
        "campaign",
        sa.Column(
            "openings",
            sa.Integer(),
            server_default=sa.text("1"),
            nullable=False,
            comment="How many people to hire",
        ),
    )
    op.add_column(
        "campaign",
        sa.Column(
            "job_description",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Plain text, never shown as HTML",
        ),
    )
    op.execute(
        """
        UPDATE campaign SET
            openings = COALESCE(campaign_job.openings, job.openings),
            job_description = job.description
        FROM campaign_job JOIN job ON job.id = campaign_job.job_id
        WHERE campaign_job.campaign_id = campaign.id
          AND campaign_job.deleted_at IS NOT DISTINCT FROM campaign.deleted_at
        """
    )
    op.create_check_constraint(
        "ck_campaign_openings_positive", "campaign", "openings >= 1"
    )
    op.drop_column("campaign", "registration_enabled")
    op.drop_column("campaign", "description")
    op.drop_table("campaign_job")
    op.drop_constraint("uq_campaign_id_organisation_id", "campaign", type_="unique")
    op.drop_table("job")
