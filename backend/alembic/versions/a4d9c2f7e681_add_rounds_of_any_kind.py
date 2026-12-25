"""add several rounds of any kind, work tasks and roleplays

An application now knows which round it is in, because a job can have several of the same
kind. People who are in a round get the round of their job with that kind. Attempts that
exist already keep the order of their questions.

The downgrade only works while nobody is in a roleplay, work task or external
round, and no mark is about a scoring guide. It drops what candidates handed in and said
in these rounds.

Revision ID: a4d9c2f7e681
Revises: e6f1b3d8a524
Create Date: 2026-12-26 12:00:00.000000

"""

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision = "a4d9c2f7e681"
down_revision = "e6f1b3d8a524"
branch_labels = None
depends_on = None

NEW_STEP_COLUMNS = {
    "application": (
        "current_step_id",
        "Round they are in, or were in when it was decided. Empty: in none yet",
    ),
    "interview_window": (
        "step_id",
        "Interview round it is for. A later interview replaces it",
    ),
    "decision": ("step_id", "move_forward: the round it opened"),
}
NEW_TABLES = (
    "work_submission",
    "work_file",
    "roleplay_line",
)
# Table: name of the check, before, after
CHECKS = {
    "application": (
        "ck_application_stage_allowed",
        "stage IN ('applied', 'test', 'interview', 'selected', 'rejected')",
        (
            "stage IN ('applied', 'test', 'interview', 'roleplay', 'work_task', "
            "'external', 'selected', 'rejected')"
        ),
    ),
    "file_asset": (
        "ck_file_asset_kind_allowed",
        "kind IN ('job_description', 'resume', 'logo')",
        "kind IN ('job_description', 'resume', 'logo', 'submission')",
    ),
    "mark": (
        "ck_mark_one_answer",
        "num_nonnulls(question_id, turn_id) = 1",
        "num_nonnulls(question_id, turn_id, criterion) = 1",
    ),
}
# Table and column: before, after
COMMENTS = {
    ("application", "stage"): (
        (
            "applied / test / interview / selected / rejected. Only a person changes it, "
            "except when the application is created"
        ),
        (
            "applied / test / interview / roleplay / work_task / external / "
            "selected / rejected. Only a person changes it, except when "
            "it is created"
        ),
    ),
    ("file_asset", "kind"): (
        "job_description / resume / logo",
        "job_description / resume / logo / submission",
    ),
    ("recommendation", "reasons"): (
        "[{text, attempt_id, question_id, turn_id}]: each about one answer",
        "[{text, attempt_id, question_id, turn_id, criterion}], one answer each",
    ),
}


def _set_checks(place: int) -> None:
    for table, values in CHECKS.items():
        op.drop_constraint(values[0], table, type_="check")
        op.create_check_constraint(values[0], table, values[place])


def _set_comments(place: int) -> None:
    for (table, column), values in COMMENTS.items():
        # As text only: the type and everything else of the column stay the same
        text = values[place].replace("'", "''")
        op.execute(f"COMMENT ON COLUMN {table}.{column} IS '{text}'")


def upgrade() -> None:
    for table, (column, comment) in NEW_STEP_COLUMNS.items():
        op.add_column(
            table, sa.Column(column, sa.String(36), nullable=True, comment=comment)
        )
        op.create_foreign_key(
            f"fk_{table}_{column}", table, "campaign_step", [column], ["id"]
        )
        op.create_index(f"ix_{table}_{column}", table, [column])
    op.add_column(
        "attempt",
        sa.Column(
            "is_shuffled",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="test: this person has the questions and options in their own order",
        ),
    )
    op.add_column(
        "mark",
        sa.Column(
            "criterion",
            sa.Integer(),
            nullable=True,
            comment="Line of the round's scoring guide, from 0, or empty",
        ),
    )
    op.create_check_constraint("ck_mark_criterion", "mark", "criterion >= 0")
    op.create_index(
        "uq_mark_attempt_id_criterion",
        "mark",
        ["attempt_id", "criterion"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL AND criterion IS NOT NULL"),
    )
    _set_checks(2)
    _set_comments(1)
    _create_tables()
    _fill()


def _fill() -> None:
    """Until now a published job had at most one round of a kind."""
    find_step = """
        (SELECT step.id FROM campaign_step AS step
         WHERE step.campaign_job_id = {job} AND step.kind = {kind}
           AND step.deleted_at IS NULL
         ORDER BY step.position LIMIT 1)
    """
    op.execute(
        "UPDATE application SET current_step_id = "
        + find_step.format(job="application.campaign_job_id", kind="application.stage")
        + " WHERE stage IN ('test', 'interview')"
    )
    op.execute(
        "UPDATE interview_window AS w SET step_id = "
        + find_step.format(job="a.campaign_job_id", kind="'interview'")
        + " FROM application AS a WHERE a.id = w.application_id"
    )
    op.execute(
        "UPDATE decision AS d SET step_id = "
        + find_step.format(job="a.campaign_job_id", kind="d.to_stage")
        + " FROM application AS a WHERE a.id = d.application_id "
        "AND d.outcome = 'move_forward'"
    )


def downgrade() -> None:
    for table in reversed(NEW_TABLES):
        op.drop_table(table)
    _set_comments(0)
    op.drop_index("uq_mark_attempt_id_criterion", table_name="mark")
    op.drop_constraint("ck_mark_criterion", "mark", type_="check")
    _set_checks(1)
    op.drop_column("mark", "criterion")
    op.drop_column("attempt", "is_shuffled")
    for table, (column, _) in NEW_STEP_COLUMNS.items():
        op.drop_index(f"ix_{table}_{column}", table_name=table)
        op.drop_constraint(f"fk_{table}_{column}", table, type_="foreignkey")
        op.drop_column(table, column)


def _create_tables() -> None:
    op.create_table(
        "work_submission",
        sa.Column("attempt_id", sa.String(length=36), nullable=False, comment="Try"),
        sa.Column(
            "body",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="The written result",
        ),
        sa.Column(
            "link",
            sa.String(length=2000),
            server_default=sa.text("''"),
            nullable=False,
            comment="Web address of the result",
        ),
        sa.Column(
            "language",
            sa.String(length=20),
            server_default=sa.text("''"),
            nullable=False,
            comment="Language of the code",
        ),
        sa.Column(
            "code",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Read by AI and people, never run",
        ),
        sa.Column(
            "saved_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
            comment="Last saved",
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
            ["attempt_id"], ["attempt.id"], name=op.f("fk_work_submission_attempt_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_work_submission")),
        comment="Text, link and code of a work task",
    )
    op.create_index(
        "uq_work_submission_attempt_id",
        "work_submission",
        ["attempt_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "work_file",
        sa.Column("attempt_id", sa.String(length=36), nullable=False, comment="Try"),
        sa.Column("file_id", sa.String(length=36), nullable=False, comment="File"),
        sa.Column(
            "text_content",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Text for the AI. Empty for an image, or when it could not be read",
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
            ["attempt_id"], ["attempt.id"], name=op.f("fk_work_file_attempt_id")
        ),
        sa.ForeignKeyConstraint(
            ["file_id"], ["file_asset.id"], name=op.f("fk_work_file_file_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_work_file")),
        comment="Files of a work task",
    )
    op.create_index(
        op.f("ix_work_file_attempt_id"), "work_file", ["attempt_id"], unique=False
    )
    op.create_index(
        op.f("ix_work_file_file_id"), "work_file", ["file_id"], unique=False
    )
    op.create_table(
        "roleplay_line",
        sa.Column("attempt_id", sa.String(length=36), nullable=False, comment="Try"),
        sa.Column(
            "position",
            sa.Integer(),
            nullable=False,
            comment="0 is the first line of the character",
        ),
        sa.Column(
            "speaker",
            sa.String(length=20),
            nullable=False,
            comment="candidate / character",
        ),
        sa.Column("body", sa.Text(), nullable=False, comment="What was said"),
        sa.Column(
            "request_id",
            sa.String(length=64),
            nullable=True,
            comment="candidate: created in the browser, stops duplicates",
        ),
        sa.Column(
            "said_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
            comment="When",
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
            "speaker IN ('candidate', 'character')",
            name="ck_roleplay_line_speaker_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["attempt_id"], ["attempt.id"], name=op.f("fk_roleplay_line_attempt_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_roleplay_line")),
        comment="The talk of a roleplay",
    )
    op.create_index(
        "uq_roleplay_line_attempt_id_position",
        "roleplay_line",
        ["attempt_id", "position"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "uq_roleplay_line_attempt_id_request_id",
        "roleplay_line",
        ["attempt_id", "request_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL AND request_id IS NOT NULL"),
    )
