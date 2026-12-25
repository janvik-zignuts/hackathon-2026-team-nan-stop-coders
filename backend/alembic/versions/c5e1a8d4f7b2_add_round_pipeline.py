"""add rounds of five kinds, their content and approval, and finalising a job

A job can have several rounds of any kind, so a question now belongs to a round.
Existing questions go to the round of their kind. Rounds of campaigns that were already
published count as approved, and their jobs as finalised.

The downgrade only works while every job has at most one test and one interview, and no
other kind of round.

Revision ID: c5e1a8d4f7b2
Revises: f2c7a9e4b6d8
Create Date: 2026-12-25 23:59:30.000000

"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision = "c5e1a8d4f7b2"
down_revision = "f2c7a9e4b6d8"
branch_labels = None
depends_on = None

QUESTION_TABLES = {"test_question": "test", "interview_question": "interview"}


def _list(name: str, comment: str) -> sa.Column:
    return sa.Column(
        name,
        postgresql.JSONB(),
        server_default=sa.text("'[]'::jsonb"),
        nullable=False,
        comment=comment,
    )


def _text(name: str, kind: sa.types.TypeEngine, comment: str) -> sa.Column:
    return sa.Column(
        name, kind, server_default=sa.text("''"), nullable=False, comment=comment
    )


def _time(name: str, comment: str) -> sa.Column:
    return sa.Column(name, sa.DateTime(timezone=True), nullable=True, comment=comment)


def _person(name: str, comment: str) -> sa.Column:
    return sa.Column(name, sa.String(36), nullable=True, comment=comment)


def upgrade() -> None:
    op.add_column(
        "job", _text("industry", sa.String(200), "Such as Healthcare or Retail")
    )
    op.add_column("job", _list("requirements", "What a person must have"))

    op.add_column(
        "campaign_job",
        _time(
            "finalised_at",
            "A person confirmed the whole setup. Empty while it can change",
        ),
    )
    op.add_column("campaign_job", _person("finalised_by", "Who did it"))
    _link_person("campaign_job", "finalised_by")

    op.add_column("campaign_skill", _list("topics", "What the skill covers"))
    op.add_column(
        "campaign_skill",
        sa.Column(
            "proof",
            sa.String(20),
            nullable=True,
            comment="How to prove it: know / explain / handle_person / make / "
            "do_physically. Empty when nobody chose",
        ),
    )
    op.create_check_constraint(
        "ck_campaign_skill_proof_allowed",
        "campaign_skill",
        "proof IN ('know', 'explain', 'handle_person', 'make', 'do_physically')",
    )

    _change_steps()
    _link_questions()
    _fill()

    op.drop_constraint("ck_campaign_setup_step", "campaign", type_="check")
    op.create_check_constraint(
        "ck_campaign_setup_step", "campaign", "setup_step BETWEEN 0 AND 4"
    )
    op.alter_column("campaign", "setup_step", comment="Setup screen to reopen, 0 to 4")


def _link_person(table: str, column: str) -> None:
    op.create_foreign_key(f"fk_{table}_{column}", table, "app_user", [column], ["id"])
    op.create_index(f"ix_{table}_{column}", table, [column])


def _change_steps() -> None:
    op.add_column(
        "campaign_step", _text("name", sa.String(120), "Name shown on screen")
    )
    op.add_column("campaign_step", _text("reason", sa.Text(), "Why AI suggested it"))
    op.add_column(
        "campaign_step",
        _list("skill_ids", "Skills of the same job that this round checks"),
    )
    op.add_column("campaign_step", _list("topics", "What the round is about"))
    op.add_column(
        "campaign_step",
        sa.Column(
            "content",
            postgresql.JSONB(),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
            comment="roleplay, work_task, external: the scenario, brief or "
            "instructions, with the scoring guide. A test and an interview have "
            "questions instead",
        ),
    )
    op.add_column(
        "campaign_step",
        _time(
            "edited_at",
            "A person last changed the round in the plan. Empty: all from AI",
        ),
    )
    op.add_column(
        "campaign_step",
        _time(
            "content_edited_at",
            "A person last changed its content. Empty: all from AI",
        ),
    )
    op.add_column(
        "campaign_step", _time("approved_at", "When a person approved the content")
    )
    op.add_column("campaign_step", _person("approved_by", "Who approved"))
    _link_person("campaign_step", "approved_by")
    op.alter_column(
        "campaign_step",
        "kind",
        comment="test / interview / roleplay / work_task / external",
    )
    op.alter_column("campaign_step", "position", comment="0 for the first round")
    op.alter_column(
        "campaign_step",
        "minutes",
        comment="Time limit, 5 to 90. An external round can take longer",
    )
    op.drop_constraint("ck_campaign_step_kind_allowed", "campaign_step", type_="check")
    op.create_check_constraint(
        "ck_campaign_step_kind_allowed",
        "campaign_step",
        "kind IN ('test', 'interview', 'roleplay', 'work_task', 'external')",
    )
    op.drop_constraint("ck_campaign_step_minutes", "campaign_step", type_="check")
    op.create_check_constraint(
        "ck_campaign_step_minutes",
        "campaign_step",
        "minutes BETWEEN 5 AND 90 OR (kind = 'external' AND minutes BETWEEN 5 AND 480)",
    )
    op.drop_index("uq_campaign_step_campaign_job_id_kind", table_name="campaign_step")
    op.create_index(
        "ix_campaign_step_campaign_job_id_position",
        "campaign_step",
        ["campaign_job_id", "position"],
    )
    op.create_table_comment("campaign_step", "Rounds of each job of a campaign")


def _link_questions() -> None:
    for table in QUESTION_TABLES:
        op.add_column(
            table,
            _person(
                "step_id",
                "Round it belongs to. Empty only for old questions without a round",
            ),
        )
        op.create_foreign_key(
            f"fk_{table}_step_id", table, "campaign_step", ["step_id"], ["id"]
        )
        op.create_index(f"ix_{table}_step_id", table, ["step_id"])


def _fill() -> None:
    op.execute(
        """
        UPDATE campaign_step
        SET name = CASE kind WHEN 'test' THEN 'Online test' ELSE 'AI interview' END
        """
    )
    for table, kind in QUESTION_TABLES.items():
        # At most one round of each kind existed until now
        op.execute(
            f"""
            UPDATE {table}
            SET step_id = campaign_step.id
            FROM campaign_step
            WHERE campaign_step.campaign_job_id = {table}.campaign_job_id
                AND campaign_step.kind = '{kind}'
                AND campaign_step.deleted_at IS NULL
            """
        )
        op.execute(
            f"""
            UPDATE campaign_step
            SET skill_ids = found.skill_ids
            FROM (
                SELECT step_id, jsonb_agg(DISTINCT skill_id) AS skill_ids
                FROM {table}
                WHERE step_id IS NOT NULL AND deleted_at IS NULL
                GROUP BY step_id
            ) AS found
            WHERE campaign_step.id = found.step_id
            """
        )
        # AI leaves updated_by empty, so these questions were changed by a person
        op.execute(
            f"""
            UPDATE campaign_step
            SET content_edited_at = now()
            WHERE EXISTS (
                SELECT 1 FROM {table}
                WHERE {table}.step_id = campaign_step.id
                    AND {table}.deleted_at IS NULL
                    AND {table}.updated_by IS NOT NULL
            )
            """
        )
    # Published before there was an approval for each round
    op.execute(
        """
        UPDATE campaign_step
        SET approved_at = campaign.published_at
        FROM campaign
        WHERE campaign.id = campaign_step.campaign_id
            AND campaign.published_at IS NOT NULL
        """
    )
    op.execute(
        """
        UPDATE campaign_job
        SET finalised_at = campaign.published_at
        FROM campaign
        WHERE campaign.id = campaign_job.campaign_id
            AND campaign.published_at IS NOT NULL
            AND campaign_job.status = 'active'
        """
    )


def downgrade() -> None:
    op.execute("UPDATE campaign SET setup_step = 3 WHERE setup_step > 3")
    op.drop_constraint("ck_campaign_setup_step", "campaign", type_="check")
    op.create_check_constraint(
        "ck_campaign_setup_step", "campaign", "setup_step BETWEEN 0 AND 3"
    )
    op.alter_column("campaign", "setup_step", comment="Setup screen to reopen, 0 to 3")

    for table in QUESTION_TABLES:
        op.drop_index(f"ix_{table}_step_id", table_name=table)
        op.drop_constraint(f"fk_{table}_step_id", table, type_="foreignkey")
        op.drop_column(table, "step_id")

    op.create_table_comment("campaign_step", "Hiring steps of each job of a campaign")
    op.drop_index(
        "ix_campaign_step_campaign_job_id_position", table_name="campaign_step"
    )
    op.create_index(
        "uq_campaign_step_campaign_job_id_kind",
        "campaign_step",
        ["campaign_job_id", "kind"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.drop_constraint("ck_campaign_step_minutes", "campaign_step", type_="check")
    op.create_check_constraint(
        "ck_campaign_step_minutes", "campaign_step", "minutes BETWEEN 5 AND 90"
    )
    op.drop_constraint("ck_campaign_step_kind_allowed", "campaign_step", type_="check")
    op.create_check_constraint(
        "ck_campaign_step_kind_allowed",
        "campaign_step",
        "kind IN ('test', 'interview')",
    )
    op.alter_column("campaign_step", "minutes", comment="Time limit, 5 to 90")
    op.alter_column("campaign_step", "position", comment="0 for the first step")
    op.alter_column("campaign_step", "kind", comment="test / interview")
    _unlink_person("campaign_step", "approved_by")
    for column in (
        "approved_by",
        "approved_at",
        "content_edited_at",
        "edited_at",
        "content",
        "topics",
        "skill_ids",
        "reason",
        "name",
    ):
        op.drop_column("campaign_step", column)

    op.drop_constraint(
        "ck_campaign_skill_proof_allowed", "campaign_skill", type_="check"
    )
    op.drop_column("campaign_skill", "proof")
    op.drop_column("campaign_skill", "topics")
    _unlink_person("campaign_job", "finalised_by")
    op.drop_column("campaign_job", "finalised_by")
    op.drop_column("campaign_job", "finalised_at")
    op.drop_column("job", "requirements")
    op.drop_column("job", "industry")


def _unlink_person(table: str, column: str) -> None:
    op.drop_index(f"ix_{table}_{column}", table_name=table)
    op.drop_constraint(f"fk_{table}_{column}", table, type_="foreignkey")
