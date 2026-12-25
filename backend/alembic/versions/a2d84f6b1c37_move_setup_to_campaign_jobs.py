"""move skills, steps and questions from the campaign to each of its jobs

The saved setup goes to the first job of a campaign, and its other jobs get a copy.
Who can apply stays on the campaign.

The upgrade stops when someone already took a step for another job than the first,
because those results belong to the shared setup. The downgrade only works while every
campaign has at most one job.

Revision ID: a2d84f6b1c37
Revises: f1a7c93e5d24
Create Date: 2026-12-25 23:00:00.000000

"""

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision = "a2d84f6b1c37"
down_revision = "f1a7c93e5d24"
branch_labels = None
depends_on = None

JOB_TABLES = ("campaign_skill", "campaign_step", "test_question", "interview_question")
AUDIT = "created_at, updated_at, created_by, updated_by"

LOCKED_COMMENT = "First candidate started: skills, steps and questions are read only"
SIMULATED_COMMENT = "True when the last suggestions came from a prepared template"


def upgrade() -> None:
    _add_columns()
    _fill_columns()
    # First, because they allow each skill, step and approval once for a campaign
    op.drop_index("uq_campaign_skill_campaign_id_name", table_name="campaign_skill")
    op.drop_index("uq_campaign_step_campaign_id_kind", table_name="campaign_step")
    op.drop_index(
        "uq_campaign_approval_campaign_id_part", table_name="campaign_approval"
    )
    _copy_to_other_jobs()
    _add_constraints()
    op.drop_column("campaign", "scoring_locked_at")
    op.drop_column("campaign", "suggestions_simulated")


def _add_columns() -> None:
    op.add_column(
        "campaign_job",
        sa.Column(
            "scoring_locked_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment=LOCKED_COMMENT,
        ),
    )
    op.add_column(
        "campaign_job",
        sa.Column(
            "suggestions_simulated",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment=SIMULATED_COMMENT,
        ),
    )
    for table in JOB_TABLES:
        op.add_column(
            table,
            sa.Column(
                "campaign_job_id",
                sa.String(length=36),
                nullable=True,
                comment="Job of the campaign",
            ),
        )
    op.add_column(
        "campaign_approval",
        sa.Column(
            "campaign_job_id",
            sa.String(length=36),
            nullable=True,
            comment="Job of the campaign. Empty for rules, which all jobs share",
        ),
    )


def _fill_columns() -> None:
    # The first job that is still in the campaign
    op.execute(
        """
        CREATE TEMPORARY TABLE first_job AS
        SELECT DISTINCT ON (campaign_id) campaign_id, id AS campaign_job_id
        FROM campaign_job
        ORDER BY campaign_id, (deleted_at IS NOT NULL), position, created_at, id
        """
    )
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1
                FROM application
                JOIN first_job ON first_job.campaign_id = application.campaign_id
                WHERE application.campaign_job_id <> first_job.campaign_job_id
                  AND application.id IN (
                      SELECT application_id FROM attempt
                      UNION ALL SELECT application_id FROM notice_acceptance
                      UNION ALL SELECT application_id FROM second_try
                      UNION ALL SELECT application_id FROM step_left_out
                      UNION ALL SELECT application_id FROM rating
                  )
            )
            THEN
                RAISE EXCEPTION 'Someone already took a step for a job that is not the '
                    'first of its campaign. Those results cannot be moved.';
            END IF;
        END $$
        """
    )
    for table in JOB_TABLES:
        op.execute(
            f"""
            UPDATE {table} SET campaign_job_id = first_job.campaign_job_id
            FROM first_job WHERE first_job.campaign_id = {table}.campaign_id
            """
        )
    op.execute(
        """
        UPDATE campaign_approval SET campaign_job_id = first_job.campaign_job_id
        FROM first_job
        WHERE first_job.campaign_id = campaign_approval.campaign_id
          AND campaign_approval.part <> 'rules'
        """
    )
    # A draft without any job: its steps are added again with the first job. The
    # questions go first, because they point to the skills
    for table in reversed(JOB_TABLES):
        op.execute(f"DELETE FROM {table} WHERE campaign_job_id IS NULL")
    op.execute(
        "DELETE FROM campaign_approval "
        "WHERE campaign_job_id IS NULL AND part <> 'rules'"
    )
    op.execute(
        """
        UPDATE campaign_job SET scoring_locked_at = campaign.scoring_locked_at
        FROM campaign, first_job
        WHERE campaign.id = campaign_job.campaign_id
          AND first_job.campaign_job_id = campaign_job.id
        """
    )
    op.execute(
        """
        UPDATE campaign_job SET suggestions_simulated = campaign.suggestions_simulated
        FROM campaign WHERE campaign.id = campaign_job.campaign_id
        """
    )
    op.execute(
        """
        UPDATE background_job
        SET subject_type = 'campaign_job', subject_id = first_job.campaign_job_id
        FROM first_job
        WHERE background_job.kind = 'suggest_setup'
          AND background_job.subject_id = first_job.campaign_id
        """
    )


def _copy_to_other_jobs() -> None:
    op.execute(
        """
        CREATE TEMPORARY TABLE skill_copy AS
        SELECT campaign_skill.id AS old_id, campaign_job.id AS campaign_job_id,
               gen_random_uuid()::text AS new_id
        FROM campaign_skill
        JOIN campaign_job ON campaign_job.campaign_id = campaign_skill.campaign_id
        WHERE campaign_job.id <> campaign_skill.campaign_job_id
          AND campaign_job.deleted_at IS NULL
          AND campaign_skill.deleted_at IS NULL
        """
    )
    skill_columns = "campaign_id, name, need, weight, reason, score_guide, position"
    op.execute(
        f"""
        INSERT INTO campaign_skill (id, campaign_job_id, {skill_columns}, {AUDIT})
        SELECT skill_copy.new_id, skill_copy.campaign_job_id, {skill_columns}, {AUDIT}
        FROM campaign_skill JOIN skill_copy ON skill_copy.old_id = campaign_skill.id
        """
    )
    for table, columns in (
        (
            "campaign_step",
            "kind, position, minutes, weight, pass_mark, monitoring, notice_version",
        ),
        ("campaign_approval", "part, approved_by, approved_at"),
    ):
        listed = ", ".join(f"old.{name}" for name in f"{columns}, {AUDIT}".split(", "))
        op.execute(
            f"""
            INSERT INTO {table} (id, campaign_job_id, campaign_id, {columns}, {AUDIT})
            SELECT gen_random_uuid()::text, campaign_job.id, old.campaign_id, {listed}
            FROM {table} AS old
            JOIN campaign_job ON campaign_job.campaign_id = old.campaign_id
            WHERE campaign_job.id <> old.campaign_job_id
              AND campaign_job.deleted_at IS NULL
              AND old.deleted_at IS NULL
            """
        )
    for table, columns in (
        (
            "test_question",
            (
                "type, body, marks, options, correct_option, expected_points, code, "
                "source, approved_by, approved_at, position"
            ),
        ),
        (
            "interview_question",
            "asked_by, body, follow_up, expected_points, source, position",
        ),
    ):
        op.execute(
            f"""
            INSERT INTO {table}
                (id, campaign_job_id, skill_id, campaign_id, {columns}, {AUDIT})
            SELECT gen_random_uuid()::text, skill_copy.campaign_job_id,
                   skill_copy.new_id, campaign_id, {columns}, {AUDIT}
            FROM {table} JOIN skill_copy ON skill_copy.old_id = {table}.skill_id
            WHERE {table}.deleted_at IS NULL
            """
        )
    op.execute("DROP TABLE skill_copy")
    op.execute("DROP TABLE first_job")


def _add_constraints() -> None:
    op.create_unique_constraint(
        "uq_campaign_job_id_campaign_id", "campaign_job", ["id", "campaign_id"]
    )
    for table in JOB_TABLES:
        op.alter_column(
            table,
            "campaign_job_id",
            existing_type=sa.String(length=36),
            existing_comment="Job of the campaign",
            nullable=False,
        )
    for table in (*JOB_TABLES, "campaign_approval"):
        op.create_foreign_key(
            f"fk_{table}_campaign_job_id_campaign_id",
            table,
            "campaign_job",
            ["campaign_job_id", "campaign_id"],
            ["id", "campaign_id"],
        )
    op.create_check_constraint(
        "ck_campaign_approval_job_matches_part",
        "campaign_approval",
        "(part = 'rules') = (campaign_job_id IS NULL)",
    )
    op.create_index(
        "ix_campaign_approval_campaign_job_id", "campaign_approval", ["campaign_job_id"]
    )

    op.create_index(
        "uq_campaign_skill_campaign_job_id_name",
        "campaign_skill",
        ["campaign_job_id", sa.text("lower(name)")],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "uq_campaign_step_campaign_job_id_kind",
        "campaign_step",
        ["campaign_job_id", "kind"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "uq_campaign_approval_campaign_id_campaign_job_id_part",
        "campaign_approval",
        ["campaign_id", sa.text("coalesce(campaign_job_id, '')"), "part"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    for table in ("test_question", "interview_question"):
        op.drop_index(f"ix_{table}_campaign_id_position", table_name=table)
        op.create_index(f"ix_{table}_campaign_id", table, ["campaign_id"])
        op.create_index(
            f"ix_{table}_campaign_job_id_position",
            table,
            ["campaign_job_id", "position"],
        )
    op.create_table_comment(
        "campaign_skill",
        "Skills of each job of a campaign",
        existing_comment="Skills of a campaign",
    )
    op.create_table_comment(
        "campaign_step",
        "Hiring steps of each job of a campaign",
        existing_comment="Hiring steps of a campaign",
    )


def downgrade() -> None:
    # Stops before changing anything when one setup cannot stand for all jobs
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM campaign_job WHERE deleted_at IS NULL
                       GROUP BY campaign_id HAVING count(*) > 1)
            THEN
                RAISE EXCEPTION 'A campaign has several jobs, each with its own setup. '
                    'The old tables cannot hold this.';
            END IF;
        END $$
        """
    )
    op.add_column(
        "campaign",
        sa.Column(
            "scoring_locked_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment=LOCKED_COMMENT,
        ),
    )
    op.add_column(
        "campaign",
        sa.Column(
            "suggestions_simulated",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment=SIMULATED_COMMENT,
        ),
    )
    op.execute(
        """
        UPDATE campaign SET
            scoring_locked_at = campaign_job.scoring_locked_at,
            suggestions_simulated = campaign_job.suggestions_simulated
        FROM campaign_job
        WHERE campaign_job.campaign_id = campaign.id
          AND campaign_job.deleted_at IS NULL
        """
    )
    op.execute(
        """
        UPDATE background_job
        SET subject_type = 'campaign', subject_id = campaign_job.campaign_id
        FROM campaign_job
        WHERE background_job.kind = 'suggest_setup'
          AND background_job.subject_id = campaign_job.id
        """
    )
    op.create_table_comment(
        "campaign_step",
        "Hiring steps of a campaign",
        existing_comment="Hiring steps of each job of a campaign",
    )
    op.create_table_comment(
        "campaign_skill",
        "Skills of a campaign",
        existing_comment="Skills of each job of a campaign",
    )
    for table in ("test_question", "interview_question"):
        op.drop_index(f"ix_{table}_campaign_job_id_position", table_name=table)
        op.drop_index(f"ix_{table}_campaign_id", table_name=table)
        op.create_index(
            f"ix_{table}_campaign_id_position", table, ["campaign_id", "position"]
        )
    op.drop_index(
        "uq_campaign_approval_campaign_id_campaign_job_id_part",
        table_name="campaign_approval",
    )
    op.create_index(
        "uq_campaign_approval_campaign_id_part",
        "campaign_approval",
        ["campaign_id", "part"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.drop_index("uq_campaign_step_campaign_job_id_kind", table_name="campaign_step")
    op.create_index(
        "uq_campaign_step_campaign_id_kind",
        "campaign_step",
        ["campaign_id", "kind"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.drop_index("uq_campaign_skill_campaign_job_id_name", table_name="campaign_skill")
    op.create_index(
        "uq_campaign_skill_campaign_id_name",
        "campaign_skill",
        ["campaign_id", sa.text("lower(name)")],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.drop_index(
        "ix_campaign_approval_campaign_job_id", table_name="campaign_approval"
    )
    op.drop_constraint(
        "ck_campaign_approval_job_matches_part", "campaign_approval", type_="check"
    )
    for table in (*JOB_TABLES, "campaign_approval"):
        op.drop_constraint(
            f"fk_{table}_campaign_job_id_campaign_id", table, type_="foreignkey"
        )
        op.drop_column(table, "campaign_job_id")
    op.drop_constraint("uq_campaign_job_id_campaign_id", "campaign_job", type_="unique")
    op.drop_column("campaign_job", "suggestions_simulated")
    op.drop_column("campaign_job", "scoring_locked_at")
