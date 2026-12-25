"""add files that HR gives to candidates

Revision ID: d2e9b7c4a158
Revises: c8a4f2b6d713
Create Date: 2026-12-26 22:00:00.000000

"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "d2e9b7c4a158"
down_revision = "c8a4f2b6d713"
branch_labels = None
depends_on = None

CHECK = "ck_file_asset_kind_allowed"
OLD_KINDS = ("job_description", "resume", "logo", "submission")


def _set_kinds(kinds: tuple[str, ...]) -> None:
    allowed = ", ".join(f"'{kind}'" for kind in kinds)
    op.drop_constraint(CHECK, "file_asset", type_="check")
    op.create_check_constraint(CHECK, "file_asset", f"kind IN ({allowed})")
    op.execute(f"COMMENT ON COLUMN file_asset.kind IS '{' / '.join(kinds)}'")


def upgrade() -> None:
    _set_kinds((*OLD_KINDS, "task_file"))


def downgrade() -> None:
    """Fails while files of HR are saved, so that none is lost."""
    _set_kinds(OLD_KINDS)
