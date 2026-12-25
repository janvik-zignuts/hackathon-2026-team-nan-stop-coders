"""add in-person interviews

Revision ID: b7e4a2c9d615
Revises: d5b8e1a4c7f3
Create Date: 2026-12-26 18:00:00.000000

"""

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision = "b7e4a2c9d615"
down_revision = "d5b8e1a4c7f3"
branch_labels = None
depends_on = None

ACTIVE_STATION = sa.text("disconnected_at IS NULL AND deleted_at IS NULL")


def upgrade() -> None:
    op.add_column(
        "interview_invitation",
        sa.Column(
            "place",
            sa.String(length=20),
            server_default=sa.text("'virtual'"),
            nullable=False,
            comment="virtual / in_person",
        ),
    )
    op.add_column(
        "interview_invitation",
        sa.Column(
            "address",
            sa.String(length=500),
            server_default=sa.text("''"),
            nullable=False,
            comment="Where to come, in person",
        ),
    )
    op.add_column(
        "interview_invitation",
        sa.Column(
            "room_name",
            sa.String(length=100),
            server_default=sa.text("''"),
            nullable=False,
            comment="Such as Room 2, in person",
        ),
    )
    op.create_check_constraint(
        "ck_interview_invitation_place_allowed",
        "interview_invitation",
        "place IN ('virtual', 'in_person')",
    )
    op.add_column(
        "message",
        sa.Column(
            "invitation_id",
            sa.String(length=36),
            nullable=True,
            comment="Voice interview it is about. Not sent after that is withdrawn",
        ),
    )
    op.create_foreign_key(
        op.f("fk_message_invitation_id"),
        "message",
        "interview_invitation",
        ["invitation_id"],
        ["id"],
    )
    op.create_index(op.f("ix_message_invitation_id"), "message", ["invitation_id"])
    op.create_table(
        "interview_station",
        sa.Column(
            "invitation_id",
            sa.String(length=36),
            nullable=False,
            comment="Which interview",
        ),
        sa.Column(
            "role",
            sa.String(length=20),
            nullable=False,
            comment="Whose computer: hr / domain / manager / technical / culture",
        ),
        sa.Column(
            "last_seen_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Last sign of life. Empty: only covered, no computer yet",
        ),
        sa.Column(
            "speech_db",
            sa.Numeric(precision=5, scale=1),
            nullable=True,
            comment="Level of the voice in the sound check",
        ),
        sa.Column(
            "noise_db",
            sa.Numeric(precision=5, scale=1),
            nullable=True,
            comment="Level of the background in the sound check",
        ),
        sa.Column(
            "has_microphone",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="The one microphone that is live",
        ),
        sa.Column(
            "covered_by",
            sa.String(length=20),
            nullable=True,
            comment="Role of the computer that speaks for this one",
        ),
        sa.Column(
            "disconnected_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When HR removed it, or another computer took its place",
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
            "role IN ('hr', 'domain', 'manager', 'technical', 'culture')",
            name="ck_interview_station_role_allowed",
        ),
        sa.CheckConstraint(
            "covered_by IS NULL OR covered_by <> role",
            name="ck_interview_station_not_covered_by_itself",
        ),
        sa.ForeignKeyConstraint(
            ["invitation_id"],
            ["interview_invitation.id"],
            name=op.f("fk_interview_station_invitation_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_interview_station")),
        comment="Computers of an in-person interview, one for each interviewer",
    )
    op.create_index(
        op.f("ix_interview_station_invitation_id"),
        "interview_station",
        ["invitation_id"],
    )
    op.create_index(
        "uq_interview_station_invitation_id_role",
        "interview_station",
        ["invitation_id", "role"],
        unique=True,
        postgresql_where=ACTIVE_STATION,
    )
    op.create_index(
        "uq_interview_station_microphone",
        "interview_station",
        ["invitation_id"],
        unique=True,
        postgresql_where=sa.text(
            "has_microphone AND disconnected_at IS NULL AND deleted_at IS NULL"
        ),
    )


def downgrade() -> None:
    op.drop_table("interview_station")
    op.drop_index(op.f("ix_message_invitation_id"), table_name="message")
    op.drop_constraint(op.f("fk_message_invitation_id"), "message", type_="foreignkey")
    op.drop_column("message", "invitation_id")
    op.drop_constraint(
        "ck_interview_invitation_place_allowed", "interview_invitation", type_="check"
    )
    op.drop_column("interview_invitation", "room_name")
    op.drop_column("interview_invitation", "address")
    op.drop_column("interview_invitation", "place")
