"""add group discussion rounds

Only the setup of the round: its kind, and the stage of the people who are in it.

Revision ID: f1a6d3b8c247
Revises: e4c7a1f9b630
Create Date: 2026-12-26 23:30:00.000000

"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "f1a6d3b8c247"
down_revision = "e4c7a1f9b630"
branch_labels = None
depends_on = None

# Table, name of the check, before, after
CHECKS = (
    (
        "campaign_step",
        "ck_campaign_step_kind_allowed",
        "kind IN ('test', 'interview', 'work_task') OR deleted_at IS NOT NULL",
        (
            "kind IN ('test', 'interview', 'work_task', 'group_discussion') "
            "OR deleted_at IS NOT NULL"
        ),
    ),
    (
        "application",
        "ck_application_stage_allowed",
        (
            "stage IN ('applied', 'test', 'interview', 'work_task', "
            "'selected', 'rejected')"
        ),
        (
            "stage IN ('applied', 'test', 'interview', 'work_task', "
            "'group_discussion', 'selected', 'rejected')"
        ),
    ),
)
# Table, column, before, after
COMMENTS = (
    (
        "campaign_step",
        "kind",
        "test / interview / work_task",
        "test / interview / work_task / group_discussion",
    ),
    (
        "campaign_step",
        "content",
        (
            "work_task: the brief with the scoring guide. A test and an interview "
            "have questions instead"
        ),
        (
            "work_task, group_discussion: the brief or topic, with the scoring "
            "guide. A test and an interview have questions instead"
        ),
    ),
    (
        "application",
        "stage",
        (
            "applied / test / interview / work_task / "
            "selected / rejected. Only a person changes it, except when "
            "it is created"
        ),
        (
            "applied / test / interview / work_task / group_discussion / "
            "selected / rejected. Only a person changes it, except when "
            "it is created"
        ),
    ),
)


def _change(place: int) -> None:
    for check in CHECKS:
        op.drop_constraint(check[1], check[0], type_="check")
        op.create_check_constraint(check[1], check[0], check[place])
    for comment in COMMENTS:
        table, column = comment[:2]
        op.execute(f"COMMENT ON COLUMN {table}.{column} IS '{comment[place]}'")


def upgrade() -> None:
    _change(3)


def downgrade() -> None:
    """Fails while a job has a group discussion, so that none is lost."""
    _change(2)
