"""remove roleplays and external rounds

A job now has online tests, AI interviews and work tasks. Rounds of the two removed kinds
are marked as deleted, together with their attempts, their emails and the decisions that
opened them. People who were in such a round wait for the next decision again. A job that
had one and is not locked yet needs the approval of its rounds again, because the shares no
longer make 100. Skills with a removed proof now use `explain`.

What was said in roleplays is dropped. The downgrade brings back the empty table and the old
rules, not the rounds.

Revision ID: e4c7a1f9b630
Revises: d2e9b7c4a158
Create Date: 2026-12-26 23:00:00.000000

"""

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision = "e4c7a1f9b630"
down_revision = "d2e9b7c4a158"
branch_labels = None
depends_on = None

KINDS = "('roleplay', 'external')"
PROOFS = "('handle_person', 'do_physically')"
REMOVED_STEPS = f"SELECT id FROM campaign_step WHERE kind IN {KINDS}"
DELETE = "deleted_at = now(), updated_at = now()"

# Table, name of the check, before, after
CHECKS = (
    (
        "campaign_skill",
        "ck_campaign_skill_proof_allowed",
        "proof IN ('know', 'explain', 'handle_person', 'make', 'do_physically')",
        "proof IN ('know', 'explain', 'make')",
    ),
    (
        "campaign_step",
        "ck_campaign_step_kind_allowed",
        "kind IN ('test', 'interview', 'roleplay', 'work_task', 'external')",
        "kind IN ('test', 'interview', 'work_task') OR deleted_at IS NOT NULL",
    ),
    (
        "campaign_step",
        "ck_campaign_step_minutes",
        "minutes BETWEEN 5 AND 90 OR (kind = 'external' AND minutes BETWEEN 5 AND 480)",
        "minutes BETWEEN 5 AND 90 OR deleted_at IS NOT NULL",
    ),
    (
        "application",
        "ck_application_stage_allowed",
        (
            "stage IN ('applied', 'test', 'interview', 'roleplay', 'work_task', "
            "'external', 'selected', 'rejected')"
        ),
        (
            "stage IN ('applied', 'test', 'interview', 'work_task', "
            "'selected', 'rejected')"
        ),
    ),
)
# Table, column, before, after
COMMENTS = (
    (
        "campaign_skill",
        "proof",
        (
            "How to prove it: know / explain / handle_person / make / "
            "do_physically. Empty when nobody chose"
        ),
        "How to prove it: know / explain / make. Empty when nobody chose",
    ),
    (
        "campaign_step",
        "kind",
        "test / interview / roleplay / work_task / external",
        "test / interview / work_task",
    ),
    (
        "campaign_step",
        "content",
        (
            "roleplay, work_task, external: the scenario, brief or instructions, "
            "with the scoring guide. A test and an interview have questions instead"
        ),
        (
            "work_task: the brief with the scoring guide. A test and an interview "
            "have questions instead"
        ),
    ),
    (
        "campaign_step",
        "minutes",
        "Time limit, 5 to 90. An external round can take longer",
        "Time limit, 5 to 90",
    ),
    (
        "application",
        "stage",
        (
            "applied / test / interview / roleplay / work_task / external / "
            "selected / rejected. Only a person changes it, except when "
            "it is created"
        ),
        (
            "applied / test / interview / work_task / "
            "selected / rejected. Only a person changes it, except when "
            "it is created"
        ),
    ),
)


def _drop_checks() -> None:
    for table, name, _, _ in CHECKS:
        op.drop_constraint(name, table, type_="check")


def _add_checks(place: int) -> None:
    for check in CHECKS:
        op.create_check_constraint(check[1], check[0], check[place])


def _set_comments(place: int) -> None:
    for comment in COMMENTS:
        table, column = comment[:2]
        op.execute(f"COMMENT ON COLUMN {table}.{column} IS '{comment[place]}'")


def upgrade() -> None:
    _drop_checks()
    _remove_rounds()
    _change_templates()
    op.drop_table("roleplay_line")
    _add_checks(3)
    _set_comments(3)


def _remove_rounds() -> None:
    op.execute(
        "UPDATE campaign_skill SET proof = 'explain', updated_at = now() "
        f"WHERE proof IN {PROOFS}"
    )
    open_jobs = (
        "SELECT link.id FROM campaign_job AS link JOIN campaign_step AS step "
        "ON step.campaign_job_id = link.id AND step.deleted_at IS NULL "
        f"WHERE step.kind IN {KINDS} AND link.scoring_locked_at IS NULL"
    )
    op.execute(
        f"UPDATE campaign_approval SET {DELETE} WHERE part = 'steps' "
        f"AND deleted_at IS NULL AND campaign_job_id IN ({open_jobs})"
    )
    op.execute(
        "UPDATE campaign_job SET finalised_at = NULL, finalised_by = NULL, "
        f"updated_at = now() WHERE id IN ({open_jobs})"
    )
    op.execute(
        "UPDATE application SET stage = 'applied', current_step_id = NULL, "
        f"updated_at = now() WHERE stage IN {KINDS}"
    )
    # Someone who was selected or rejected after such a round keeps that result
    op.execute(
        "UPDATE application SET current_step_id = NULL, updated_at = now() "
        f"WHERE current_step_id IN ({REMOVED_STEPS})"
    )
    for table in ("attempt", "second_try", "step_left_out"):
        op.execute(
            f"UPDATE {table} SET {DELETE} WHERE deleted_at IS NULL "
            f"AND step_id IN ({REMOVED_STEPS})"
        )
    op.execute(
        f"UPDATE decision SET {DELETE} WHERE deleted_at IS NULL AND to_stage IN {KINDS}"
    )
    op.execute(
        f"UPDATE message SET {DELETE} WHERE deleted_at IS NULL "
        "AND template IN ('roleplay_open', 'external_invite')"
    )
    op.execute(
        f"UPDATE background_job SET {DELETE} WHERE deleted_at IS NULL "
        "AND (kind = 'roleplay_reply' OR (kind = 'match_round_request' AND ("
        """payload -> 'options' @> '[{"kind": "roleplay"}]' OR """
        """payload -> 'options' @> '[{"kind": "external"}]')))"""
    )
    op.execute(
        f"UPDATE campaign_step SET {DELETE} "
        f"WHERE deleted_at IS NULL AND kind IN {KINDS}"
    )


def _change_templates() -> None:
    """Saved setups lose the rounds and proofs too, or they could not be loaded."""
    op.execute(
        f"""
        UPDATE job_template SET updated_at = now(), setup = setup || jsonb_build_object(
            'rounds', (
                SELECT coalesce(jsonb_agg(item ORDER BY place), '[]'::jsonb)
                FROM jsonb_array_elements(setup -> 'rounds')
                    WITH ORDINALITY AS rounds(item, place)
                WHERE item ->> 'kind' NOT IN {KINDS}
            ),
            'skills', (
                SELECT coalesce(jsonb_agg(
                    CASE WHEN item ->> 'proof' IN {PROOFS}
                        THEN jsonb_set(item, '{{proof}}', '"explain"') ELSE item END
                    ORDER BY place
                ), '[]'::jsonb)
                FROM jsonb_array_elements(setup -> 'skills')
                    WITH ORDINALITY AS skills(item, place)
            )
        )
        WHERE jsonb_typeof(setup -> 'rounds') = 'array'
            AND jsonb_typeof(setup -> 'skills') = 'array'
        """
    )


def downgrade() -> None:
    _drop_checks()
    _add_checks(2)
    _set_comments(2)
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
