"""add the skills of a job, for people added without a campaign

A campaign keeps its own skills for each of its jobs. A person added directly for a
job has no campaign, so their resume is matched against these.

Revision ID: d8f3b6a2c4e7
Revises: c6a4e8d2f9b1
Create Date: 2026-12-25 22:30:00.000000

"""

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision = "d8f3b6a2c4e7"
down_revision = "c6a4e8d2f9b1"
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
        "job_skill",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column("job_id", sa.String(length=36), nullable=False, comment="Job"),
        sa.Column("name", sa.String(length=120), nullable=False, comment="Skill name"),
        sa.Column(
            "need",
            sa.String(length=20),
            server_default=sa.text("'required'"),
            nullable=False,
            comment="required / preferred. A required skill counts twice in the match",
        ),
        sa.Column(
            "position",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Order on screen",
        ),
        *_audit_columns(),
        sa.CheckConstraint(
            "need IN ('required', 'preferred')", name="ck_job_skill_need_allowed"
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name="fk_job_skill_organisation_id",
        ),
        sa.ForeignKeyConstraint(
            ["job_id", "organisation_id"],
            ["job.id", "job.organisation_id"],
            name="fk_job_skill_job_id_organisation_id",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_job_skill"),
        comment="Skills of a job, for people added without a campaign",
    )
    op.create_index(
        "uq_job_skill_job_id_name",
        "job_skill",
        ["job_id", sa.text("lower(name)")],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )


def downgrade() -> None:
    op.drop_index("uq_job_skill_job_id_name", table_name="job_skill")
    op.drop_table("job_skill")
