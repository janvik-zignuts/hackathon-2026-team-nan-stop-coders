"""add templates, interview setup, resume questions and recommendations

Revision ID: a7e3c5d91b48
Revises: c5e1a8d4f7b2
Create Date: 2026-12-25 23:30:00.000000

"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision = "a7e3c5d91b48"
down_revision = "c5e1a8d4f7b2"
branch_labels = None
depends_on = None

OLD_ROLES = "('hr', 'domain', 'manager')"
NEW_ROLES = "('hr', 'domain', 'manager', 'technical', 'culture')"
# (table, column, check)
ROLE_COLUMNS = (
    ("interview_question", "asked_by", "ck_interview_question_asked_by_allowed"),
    ("interview_turn", "asked_by", "ck_interview_turn_asked_by_allowed"),
    ("ai_interviewer", "role", "ck_ai_interviewer_role_allowed"),
)

# Everything that decides how people are measured
LOCKED_TABLES = (
    "campaign_skill",
    "campaign_step",
    "test_question",
    "interview_question",
)

REFUSE_SETUP_CHANGE = """
CREATE FUNCTION refuse_locked_setup_change() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    free_columns text[] := ARRAY['updated_at', 'updated_by', 'is_deleted'];
    job_ids text[] := ARRAY[]::text[];
BEGIN
    -- Monitoring does not change what anyone is measured on
    IF TG_TABLE_NAME = 'campaign_step' THEN
        free_columns := free_columns || ARRAY['monitoring', 'notice_version'];
    END IF;
    IF TG_OP = 'UPDATE' THEN
        IF (to_jsonb(NEW) - free_columns) = (to_jsonb(OLD) - free_columns) THEN
            RETURN NEW;
        END IF;
    END IF;
    IF TG_OP <> 'INSERT' THEN
        job_ids := job_ids || OLD.campaign_job_id::text;
    END IF;
    IF TG_OP <> 'DELETE' THEN
        job_ids := job_ids || NEW.campaign_job_id::text;
    END IF;
    IF EXISTS (
        SELECT 1 FROM campaign_job
        WHERE id = ANY (job_ids) AND scoring_locked_at IS NOT NULL
    ) THEN
        RAISE EXCEPTION 'The setup of this job is locked since the first application'
            USING ERRCODE = 'check_violation';
    END IF;
    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    RETURN NEW;
END;
$$
"""

REFUSE_JOB_CHANGE = """
CREATE FUNCTION refuse_locked_job_change() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM campaign_job
        WHERE job_id = OLD.id AND scoring_locked_at IS NOT NULL
    ) THEN
        RAISE EXCEPTION 'The details of this job are locked since the first application'
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END;
$$
"""

REFUSE_UNLOCK = """
CREATE FUNCTION refuse_setup_unlock() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'A locked setup cannot be opened again'
        USING ERRCODE = 'check_violation';
END;
$$
"""

# The title, openings and status can still change
JOB_TRIGGER = """
CREATE TRIGGER tr_job_locked BEFORE UPDATE ON job FOR EACH ROW
WHEN (
    (OLD.description, OLD.industry, OLD.requirements, OLD.department,
     OLD.employment_type, OLD.experience_min, OLD.experience_max)
    IS DISTINCT FROM
    (NEW.description, NEW.industry, NEW.requirements, NEW.department,
     NEW.employment_type, NEW.experience_min, NEW.experience_max)
)
EXECUTE FUNCTION refuse_locked_job_change()
"""

UNLOCK_TRIGGER = """
CREATE TRIGGER tr_campaign_job_unlock BEFORE UPDATE ON campaign_job FOR EACH ROW
WHEN (OLD.scoring_locked_at IS NOT NULL AND NEW.scoring_locked_at IS NULL)
EXECUTE FUNCTION refuse_setup_unlock()
"""


def _set_roles(roles: str, comment: str, old_comment: str) -> None:
    for table, column, check in ROLE_COLUMNS:
        op.drop_constraint(op.f(check), table, type_="check")
        op.create_check_constraint(op.f(check), table, f"{column} IN {roles}")
        op.alter_column(
            table,
            column,
            existing_type=sa.String(length=20),
            existing_nullable=False,
            comment=comment,
            existing_comment=old_comment,
        )


OLD_ROLE_COMMENT = "hr / domain / manager"
NEW_ROLE_COMMENT = "hr / domain / manager / technical / culture"
OLD_LOCK_COMMENT = "First candidate started: skills, steps and questions are read only"
NEW_LOCK_COMMENT = "First application or invite: the setup is read only from then on"
OLD_TURN_COMMENT = "Empty for the question about the candidate's own test answer"
NEW_TURN_COMMENT = (
    "Must-ask question. Empty for one about the resume or own test answer"
)


def _set_comments(lock: str, old_lock: str, question: str, old_question: str) -> None:
    op.alter_column(
        "campaign_job",
        "scoring_locked_at",
        existing_type=sa.DateTime(timezone=True),
        existing_nullable=True,
        comment=lock,
        existing_comment=old_lock,
    )
    op.alter_column(
        "interview_turn",
        "question_id",
        existing_type=sa.String(length=36),
        existing_nullable=True,
        comment=question,
        existing_comment=old_question,
    )


def upgrade() -> None:
    op.create_table(
        "job_template",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column(
            "name",
            sa.String(length=120),
            nullable=False,
            comment="Name shown in the list",
        ),
        sa.Column(
            "setup",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            comment="Job details, skills, rounds and questions. Checked each time it is loaded. Never anything about a candidate",
        ),
        sa.Column(
            "schema_version",
            sa.Integer(),
            nullable=False,
            comment="Form of `setup`, so that old templates still load",
        ),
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
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_job_template_organisation_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_job_template")),
        comment="Saved job setups of an organisation",
    )
    op.create_index(
        "ix_job_template_organisation_id_created_at",
        "job_template",
        ["organisation_id", "created_at"],
        unique=False,
    )
    op.create_table(
        "candidate_question",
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
            comment="Candidate and job",
        ),
        sa.Column(
            "step_id", sa.String(length=36), nullable=False, comment="Interview round"
        ),
        sa.Column(
            "skill_id",
            sa.String(length=36),
            nullable=False,
            comment="An approved skill of the job",
        ),
        sa.Column(
            "file_id",
            sa.String(length=36),
            nullable=False,
            comment="The resume it was made from",
        ),
        sa.Column(
            "asked_by",
            sa.String(length=20),
            nullable=False,
            comment="hr / domain / manager / technical / culture",
        ),
        sa.Column("body", sa.Text(), nullable=False, comment="The question"),
        sa.Column(
            "follow_up",
            sa.Text(),
            nullable=False,
            comment="Asked at most once after the answer",
        ),
        sa.Column(
            "expected_points",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
            comment="What a good answer covers",
        ),
        sa.Column(
            "resume_quote",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="The resume line it is about",
        ),
        sa.Column(
            "edited_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="A person last changed it. Empty: all from AI",
        ),
        sa.Column(
            "position",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Order in the interview",
        ),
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
        sa.CheckConstraint(
            "asked_by IN ('hr', 'domain', 'manager', 'technical', 'culture')",
            name="ck_candidate_question_asked_by_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["application.id"],
            name=op.f("fk_candidate_question_application_id"),
        ),
        sa.ForeignKeyConstraint(
            ["file_id"], ["file_asset.id"], name=op.f("fk_candidate_question_file_id")
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_candidate_question_organisation_id"),
        ),
        sa.ForeignKeyConstraint(
            ["skill_id"],
            ["campaign_skill.id"],
            name=op.f("fk_candidate_question_skill_id"),
        ),
        sa.ForeignKeyConstraint(
            ["step_id"],
            ["campaign_step.id"],
            name=op.f("fk_candidate_question_step_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_candidate_question")),
        comment="Interview questions about the resume of one candidate",
    )
    op.create_index(
        "ix_candidate_question_application_id_step_id_position",
        "candidate_question",
        ["application_id", "step_id", "position"],
        unique=False,
    )
    op.create_index(
        op.f("ix_candidate_question_file_id"),
        "candidate_question",
        ["file_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_candidate_question_organisation_id"),
        "candidate_question",
        ["organisation_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_candidate_question_skill_id"),
        "candidate_question",
        ["skill_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_candidate_question_step_id"),
        "candidate_question",
        ["step_id"],
        unique=False,
    )
    op.create_table(
        "recommendation",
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
            comment="Candidate and job",
        ),
        sa.Column(
            "label",
            sa.String(length=30),
            nullable=False,
            comment="recommend_advance / review_further / not_recommended",
        ),
        sa.Column(
            "confidence",
            sa.String(length=10),
            nullable=False,
            comment="low / medium / high",
        ),
        sa.Column(
            "summary",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="One or two sentences",
        ),
        sa.Column(
            "reasons",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
            comment="[{text, attempt_id, question_id, turn_id}]: each about one answer",
        ),
        sa.Column(
            "skill_ids_not_covered",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
            comment="Skills without any answer",
        ),
        sa.Column(
            "based_on_at",
            sa.DateTime(timezone=True),
            nullable=False,
            comment="When the marks were read. Later ones are new",
        ),
        sa.Column(
            "is_simulated",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="Made from the scores, without AI",
        ),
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
        sa.CheckConstraint(
            "confidence IN ('low', 'medium', 'high')",
            name="ck_recommendation_confidence_allowed",
        ),
        sa.CheckConstraint(
            "label IN ('recommend_advance', 'review_further', 'not_recommended')",
            name="ck_recommendation_label_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["application.id"],
            name=op.f("fk_recommendation_application_id"),
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_recommendation_organisation_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_recommendation")),
        comment="AI's suggestion for each application. A person decides",
    )
    op.create_index(
        op.f("ix_recommendation_organisation_id"),
        "recommendation",
        ["organisation_id"],
        unique=False,
    )
    op.create_index(
        "uq_recommendation_application_id",
        "recommendation",
        ["application_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.add_column(
        "campaign_job",
        sa.Column(
            "source_template_id",
            sa.String(length=36),
            nullable=True,
            comment="Saved template it was made from. The job has its own copy",
        ),
    )
    op.add_column(
        "campaign_job",
        sa.Column(
            "source_template_code",
            sa.String(length=20),
            nullable=True,
            comment="Ready-made template it was made from",
        ),
    )
    op.add_column(
        "campaign_step",
        sa.Column(
            "interview_setup",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
            comment="interview: who asks, which part each one leads, and the share of questions about the resume. Empty: the three standard interviewers",
        ),
    )
    op.add_column(
        "interview_turn",
        sa.Column(
            "candidate_question_id",
            sa.String(length=36),
            nullable=True,
            comment="The question about the candidate's resume, or empty",
        ),
    )
    op.add_column(
        "mark",
        sa.Column(
            "covered_points",
            postgresql.JSONB(none_as_null=True, astext_type=sa.Text()),
            nullable=True,
            comment="Expected points the answer covers, from AI. Empty: not checked",
        ),
    )
    op.add_column(
        "mark",
        sa.Column(
            "missed_points",
            postgresql.JSONB(none_as_null=True, astext_type=sa.Text()),
            nullable=True,
            comment="Expected points that are missing, from AI",
        ),
    )

    for table, column, target in (
        ("campaign_job", "source_template_id", "job_template"),
        ("interview_turn", "candidate_question_id", "candidate_question"),
    ):
        op.create_foreign_key(
            op.f(f"fk_{table}_{column}"), table, target, [column], ["id"]
        )
        op.create_index(op.f(f"ix_{table}_{column}"), table, [column])
    _set_roles(NEW_ROLES, NEW_ROLE_COMMENT, OLD_ROLE_COMMENT)
    _set_comments(
        NEW_LOCK_COMMENT, OLD_LOCK_COMMENT, NEW_TURN_COMMENT, OLD_TURN_COMMENT
    )

    # Jobs that people already applied for are locked too
    op.execute(
        """
        UPDATE campaign_job
        SET scoring_locked_at = first.created_at
        FROM (
            SELECT campaign_job_id, min(created_at) AS created_at
            FROM application
            WHERE campaign_job_id IS NOT NULL
            GROUP BY campaign_job_id
        ) AS first
        WHERE campaign_job.id = first.campaign_job_id
          AND campaign_job.scoring_locked_at IS NULL
        """
    )

    # The API refuses these changes first. This is for everything that goes around it
    op.execute(REFUSE_SETUP_CHANGE)
    for table in LOCKED_TABLES:
        op.execute(
            f"CREATE TRIGGER tr_{table}_locked BEFORE INSERT OR UPDATE OR DELETE "
            f"ON {table} FOR EACH ROW EXECUTE FUNCTION refuse_locked_setup_change()"
        )
    op.execute(REFUSE_JOB_CHANGE)
    op.execute(JOB_TRIGGER)
    op.execute(REFUSE_UNLOCK)
    op.execute(UNLOCK_TRIGGER)


def downgrade() -> None:
    """Stops when an interviewer or question has a role that the old version lacks."""
    op.execute("DROP TRIGGER tr_campaign_job_unlock ON campaign_job")
    op.execute("DROP FUNCTION refuse_setup_unlock()")
    op.execute("DROP TRIGGER tr_job_locked ON job")
    op.execute("DROP FUNCTION refuse_locked_job_change()")
    for table in LOCKED_TABLES:
        op.execute(f"DROP TRIGGER tr_{table}_locked ON {table}")
    op.execute("DROP FUNCTION refuse_locked_setup_change()")

    _set_comments(
        OLD_LOCK_COMMENT, NEW_LOCK_COMMENT, OLD_TURN_COMMENT, NEW_TURN_COMMENT
    )
    _set_roles(OLD_ROLES, OLD_ROLE_COMMENT, NEW_ROLE_COMMENT)
    for table, column in (
        ("interview_turn", "candidate_question_id"),
        ("campaign_job", "source_template_id"),
    ):
        op.drop_index(op.f(f"ix_{table}_{column}"), table_name=table)
        op.drop_constraint(op.f(f"fk_{table}_{column}"), table, type_="foreignkey")
    for table, column in (
        ("mark", "missed_points"),
        ("mark", "covered_points"),
        ("interview_turn", "candidate_question_id"),
        ("campaign_step", "interview_setup"),
        ("campaign_job", "source_template_code"),
        ("campaign_job", "source_template_id"),
    ):
        op.drop_column(table, column)
    # Their indexes go with them
    for table in ("recommendation", "candidate_question", "job_template"):
        op.drop_table(table)
