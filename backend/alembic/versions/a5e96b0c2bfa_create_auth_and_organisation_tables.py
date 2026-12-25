"""create auth and organisation tables

Revision ID: a5e96b0c2bfa
Revises:
Create Date: 2026-12-25 11:29:59.745153

"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = "a5e96b0c2bfa"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "access_module",
        sa.Column(
            "code",
            sa.String(length=80),
            nullable=False,
            comment="Stable module key e.g. campaigns",
        ),
        sa.Column(
            "name", sa.String(length=120), nullable=False, comment="Display label"
        ),
        sa.Column("description", sa.Text(), nullable=True, comment="Module purpose"),
        sa.Column(
            "is_core",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="Core modules are always on: dashboard, team, settings",
        ),
        sa.Column(
            "position",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Order in the menu",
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_access_module")),
        sa.UniqueConstraint("code", name=op.f("uq_access_module_code")),
        comment="Fixed list of modules",
    )
    op.create_table(
        "app_user",
        sa.Column("name", sa.String(length=200), nullable=False, comment="Full name"),
        sa.Column(
            "email",
            sa.String(length=200),
            nullable=False,
            comment="Saved in small letters",
        ),
        sa.Column(
            "password_hash",
            sa.Text(),
            nullable=False,
            comment="Hashed password, never the real one",
        ),
        sa.Column(
            "is_platform_admin",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="Verviq team only; can never be set by sign-up",
        ),
        sa.Column(
            "is_demo",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="Marks demo accounts",
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
            comment="Off blocks login at once",
        ),
        sa.Column(
            "email_verified_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When the email was confirmed",
        ),
        sa.Column(
            "failed_login_count",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Wrong passwords in a row; reset after a successful login",
        ),
        sa.Column(
            "locked_until",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Login is blocked until this time",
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_app_user")),
        comment="Everyone who logs in. Candidates are not here",
    )
    op.create_index(
        "uq_app_user_email",
        "app_user",
        [sa.text("lower(email)")],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "organisation",
        sa.Column(
            "name", sa.String(length=200), nullable=False, comment="Organisation name"
        ),
        sa.Column(
            "slug",
            sa.String(length=200),
            nullable=False,
            comment="Short name for web addresses",
        ),
        sa.Column(
            "industry",
            sa.String(length=200),
            server_default=sa.text("''"),
            nullable=False,
            comment="Type of business",
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'pending'"),
            nullable=False,
            comment="pending / invited / active / inactive / rejected",
        ),
        sa.Column(
            "join_method",
            sa.String(length=20),
            server_default=sa.text("'request'"),
            nullable=False,
            comment="request / platform_invite",
        ),
        sa.Column(
            "brand_colour",
            sa.String(length=20),
            server_default=sa.text("''"),
            nullable=False,
            comment="Colour used in their workspace",
        ),
        sa.Column(
            "is_demo",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="Marks demo organisations",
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
        sa.CheckConstraint(
            "join_method IN ('request', 'platform_invite')",
            name="ck_organisation_join_method_allowed",
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'invited', 'active', 'inactive', 'rejected')",
            name="ck_organisation_status_allowed",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_organisation")),
        comment="Companies using Verviq",
    )
    op.create_index("ix_organisation_status", "organisation", ["status"], unique=False)
    op.create_index(
        "uq_organisation_slug",
        "organisation",
        [sa.text("lower(slug)")],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "audit_event",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=True,
            comment="Empty only for platform-level events",
        ),
        sa.Column(
            "actor_id",
            sa.String(length=36),
            nullable=True,
            comment="Empty for system actions and candidates; see actor_label",
        ),
        sa.Column(
            "actor_label",
            sa.String(length=200),
            nullable=False,
            comment="Name at the time, or system / candidate",
        ),
        sa.Column(
            "action",
            sa.String(length=200),
            nullable=False,
            comment="What happened, such as role.updated",
        ),
        sa.Column(
            "entity_type",
            sa.String(length=40),
            nullable=False,
            comment="Table that changed",
        ),
        sa.Column(
            "entity_id",
            sa.String(length=200),
            nullable=False,
            comment="Record that changed",
        ),
        sa.Column(
            "before",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
            comment="Old values; no secrets",
        ),
        sa.Column(
            "after",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
            comment="New values; no secrets",
        ),
        sa.Column(
            "request_id",
            sa.String(length=64),
            nullable=True,
            comment="Same ID as in the error log",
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
        sa.ForeignKeyConstraint(
            ["actor_id"], ["app_user.id"], name=op.f("fk_audit_event_actor_id")
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_audit_event_organisation_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_audit_event")),
        comment="Who changed what; rows are never edited",
    )
    op.create_index(
        op.f("ix_audit_event_actor_id"), "audit_event", ["actor_id"], unique=False
    )
    op.create_index(
        op.f("ix_audit_event_organisation_id"),
        "audit_event",
        ["organisation_id"],
        unique=False,
    )
    op.create_index(
        "ix_audit_event_organisation_id_created_at",
        "audit_event",
        ["organisation_id", "created_at"],
        unique=False,
    )
    op.create_table(
        "membership",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column(
            "user_id", sa.String(length=36), nullable=False, comment="The person"
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'active'"),
            nullable=False,
            comment="active / inactive",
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
        sa.CheckConstraint(
            "status IN ('active', 'inactive')", name="ck_membership_status_allowed"
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_membership_organisation_id"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["app_user.id"], name=op.f("fk_membership_user_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_membership")),
        sa.UniqueConstraint(
            "id", "organisation_id", name="uq_membership_id_organisation"
        ),
        comment="Links a person to an organisation",
    )
    op.create_index(
        op.f("ix_membership_organisation_id"),
        "membership",
        ["organisation_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_membership_user_id"), "membership", ["user_id"], unique=False
    )
    op.create_index(
        "uq_membership_organisation_id_user_id",
        "membership",
        ["organisation_id", "user_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "organisation_module",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column(
            "module_id", sa.String(length=36), nullable=False, comment="The module"
        ),
        sa.Column(
            "is_enabled",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="No row or false means off",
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
        sa.ForeignKeyConstraint(
            ["module_id"],
            ["access_module.id"],
            name=op.f("fk_organisation_module_module_id"),
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_organisation_module_organisation_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_organisation_module")),
        comment="Which modules an organisation has",
    )
    op.create_index(
        op.f("ix_organisation_module_module_id"),
        "organisation_module",
        ["module_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_organisation_module_organisation_id"),
        "organisation_module",
        ["organisation_id"],
        unique=False,
    )
    op.create_index(
        "uq_organisation_module_organisation_id_module_id",
        "organisation_module",
        ["organisation_id", "module_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "organisation_role",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Role owner",
        ),
        sa.Column(
            "code",
            sa.String(length=40),
            nullable=True,
            comment="organisation_admin / recruiter / member; empty for custom roles",
        ),
        sa.Column(
            "name",
            sa.String(length=120),
            nullable=False,
            comment="Unique name within organisation",
        ),
        sa.Column("description", sa.Text(), nullable=True, comment="Role purpose"),
        sa.Column(
            "is_system",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="Protect built-in roles from deletion",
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
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_organisation_role_organisation_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_organisation_role")),
        sa.UniqueConstraint(
            "id", "organisation_id", name="uq_organisation_role_id_organisation"
        ),
        comment="Roles inside one organisation",
    )
    op.create_index(
        op.f("ix_organisation_role_organisation_id"),
        "organisation_role",
        ["organisation_id"],
        unique=False,
    )
    op.create_index(
        "uq_organisation_role_organisation_id_code",
        "organisation_role",
        ["organisation_id", "code"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "uq_organisation_role_organisation_id_name",
        "organisation_role",
        ["organisation_id", sa.text("lower(name)")],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "organisation_status_event",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column(
            "from_status",
            sa.String(length=20),
            nullable=True,
            comment="pending / invited / active / inactive / rejected",
        ),
        sa.Column(
            "to_status",
            sa.String(length=20),
            nullable=False,
            comment="pending / invited / active / inactive / rejected",
        ),
        sa.Column(
            "reason",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Why it changed, such as the reason for rejection",
        ),
        sa.Column(
            "actor_id",
            sa.String(length=36),
            nullable=True,
            comment="Who changed it; empty for the first request",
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
        sa.CheckConstraint(
            "from_status IN ('pending', 'invited', 'active', 'inactive', 'rejected')",
            name="ck_organisation_status_event_from_status_allowed",
        ),
        sa.CheckConstraint(
            "to_status IN ('pending', 'invited', 'active', 'inactive', 'rejected')",
            name="ck_organisation_status_event_to_status_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["actor_id"],
            ["app_user.id"],
            name=op.f("fk_organisation_status_event_actor_id"),
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_organisation_status_event_organisation_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_organisation_status_event")),
        comment="History of approvals, rejections and deactivations",
    )
    op.create_index(
        op.f("ix_organisation_status_event_actor_id"),
        "organisation_status_event",
        ["actor_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_organisation_status_event_organisation_id"),
        "organisation_status_event",
        ["organisation_id"],
        unique=False,
    )
    op.create_table(
        "permission",
        sa.Column(
            "module_id",
            sa.String(length=36),
            nullable=False,
            comment="Module owning permission",
        ),
        sa.Column(
            "code",
            sa.String(length=120),
            nullable=False,
            comment="Stable code e.g. campaigns.read",
        ),
        sa.Column(
            "description", sa.Text(), nullable=True, comment="Meaning of this action"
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
        sa.ForeignKeyConstraint(
            ["module_id"], ["access_module.id"], name=op.f("fk_permission_module_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_permission")),
        sa.UniqueConstraint("code", name=op.f("uq_permission_code")),
        comment="Fixed list of actions in each module",
    )
    op.create_index(
        op.f("ix_permission_module_id"), "permission", ["module_id"], unique=False
    )
    op.create_table(
        "user_session",
        sa.Column(
            "user_id", sa.String(length=36), nullable=False, comment="The person"
        ),
        sa.Column(
            "token_hash",
            sa.String(length=200),
            nullable=False,
            comment="Hash of the cookie value",
        ),
        sa.Column(
            "expires_at",
            sa.DateTime(timezone=True),
            nullable=False,
            comment="Login ends at this time",
        ),
        sa.Column(
            "revoked_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Set on logout or when access is removed",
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
        sa.ForeignKeyConstraint(
            ["user_id"], ["app_user.id"], name=op.f("fk_user_session_user_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_session")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_user_session_token_hash")),
        comment="Logged-in sessions; can be cancelled at once",
    )
    op.create_index(
        op.f("ix_user_session_user_id"), "user_session", ["user_id"], unique=False
    )
    op.create_index(
        "ix_user_session_user_id_expires_at",
        "user_session",
        ["user_id", "expires_at"],
        unique=False,
    )
    op.create_table(
        "membership_module",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column(
            "membership_id", sa.String(length=36), nullable=False, comment="The member"
        ),
        sa.Column(
            "module_id", sa.String(length=36), nullable=False, comment="The module"
        ),
        sa.Column(
            "is_enabled",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="No row means follow the role; false means off. Can never add access",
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
        sa.ForeignKeyConstraint(
            ["membership_id", "organisation_id"],
            ["membership.id", "membership.organisation_id"],
            name="fk_membership_module_membership_same_organisation",
        ),
        sa.ForeignKeyConstraint(
            ["membership_id"],
            ["membership.id"],
            name=op.f("fk_membership_module_membership_id"),
        ),
        sa.ForeignKeyConstraint(
            ["module_id"],
            ["access_module.id"],
            name=op.f("fk_membership_module_module_id"),
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_membership_module_organisation_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_membership_module")),
        comment="Switches a module off for one member",
    )
    op.create_index(
        op.f("ix_membership_module_membership_id"),
        "membership_module",
        ["membership_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_membership_module_module_id"),
        "membership_module",
        ["module_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_membership_module_organisation_id"),
        "membership_module",
        ["organisation_id"],
        unique=False,
    )
    op.create_index(
        "uq_membership_module_membership_id_module_id",
        "membership_module",
        ["membership_id", "module_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "membership_role",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Tenant scope for composite constraints",
        ),
        sa.Column(
            "membership_id",
            sa.String(length=36),
            nullable=False,
            comment="Active membership",
        ),
        sa.Column(
            "role_id",
            sa.String(length=36),
            nullable=False,
            comment="Role in the same organisation",
        ),
        sa.Column(
            "assigned_by_membership_id",
            sa.String(length=36),
            nullable=True,
            comment="Who assigned role",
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
        sa.ForeignKeyConstraint(
            ["assigned_by_membership_id"],
            ["membership.id"],
            name=op.f("fk_membership_role_assigned_by_membership_id"),
        ),
        sa.ForeignKeyConstraint(
            ["membership_id", "organisation_id"],
            ["membership.id", "membership.organisation_id"],
            name="fk_membership_role_membership_same_organisation",
        ),
        sa.ForeignKeyConstraint(
            ["membership_id"],
            ["membership.id"],
            name=op.f("fk_membership_role_membership_id"),
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_membership_role_organisation_id"),
        ),
        sa.ForeignKeyConstraint(
            ["role_id", "organisation_id"],
            ["organisation_role.id", "organisation_role.organisation_id"],
            name="fk_membership_role_role_same_organisation",
        ),
        sa.ForeignKeyConstraint(
            ["role_id"],
            ["organisation_role.id"],
            name=op.f("fk_membership_role_role_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_membership_role")),
        comment="Which roles a member has",
    )
    op.create_index(
        op.f("ix_membership_role_assigned_by_membership_id"),
        "membership_role",
        ["assigned_by_membership_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_membership_role_membership_id"),
        "membership_role",
        ["membership_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_membership_role_organisation_id"),
        "membership_role",
        ["organisation_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_membership_role_role_id"), "membership_role", ["role_id"], unique=False
    )
    op.create_index(
        "uq_membership_role_membership_id_role_id",
        "membership_role",
        ["membership_id", "role_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "organisation_settings",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="One settings record per organisation",
        ),
        sa.Column(
            "timezone",
            sa.String(length=64),
            server_default=sa.text("'Asia/Kolkata'"),
            nullable=False,
            comment="IANA timezone",
        ),
        sa.Column(
            "locale",
            sa.String(length=20),
            server_default=sa.text("'en-IN'"),
            nullable=False,
            comment="Language and format",
        ),
        sa.Column(
            "retention_days",
            sa.Integer(),
            nullable=True,
            comment="Retention policy after approval",
        ),
        sa.Column(
            "monitoring_defaults",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
            comment="Default proctoring settings (Phase 2)",
        ),
        sa.Column(
            "updated_by_membership_id",
            sa.String(length=36),
            nullable=True,
            comment="Who changed settings",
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
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_organisation_settings_organisation_id"),
        ),
        sa.ForeignKeyConstraint(
            ["updated_by_membership_id"],
            ["membership.id"],
            name=op.f("fk_organisation_settings_updated_by_membership_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_organisation_settings")),
        sa.UniqueConstraint(
            "organisation_id", name=op.f("uq_organisation_settings_organisation_id")
        ),
        comment="Settings for one organisation",
    )
    op.create_index(
        op.f("ix_organisation_settings_updated_by_membership_id"),
        "organisation_settings",
        ["updated_by_membership_id"],
        unique=False,
    )
    op.create_table(
        "role_permission",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Tenant scope; enforce same tenant as role",
        ),
        sa.Column(
            "role_id",
            sa.String(length=36),
            nullable=False,
            comment="Organisation-specific role",
        ),
        sa.Column(
            "permission_id",
            sa.String(length=36),
            nullable=False,
            comment="Granted module action",
        ),
        sa.Column(
            "granted_by_membership_id",
            sa.String(length=36),
            nullable=True,
            comment="Who changed permission",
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
        sa.ForeignKeyConstraint(
            ["granted_by_membership_id"],
            ["membership.id"],
            name=op.f("fk_role_permission_granted_by_membership_id"),
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_role_permission_organisation_id"),
        ),
        sa.ForeignKeyConstraint(
            ["permission_id"],
            ["permission.id"],
            name=op.f("fk_role_permission_permission_id"),
        ),
        sa.ForeignKeyConstraint(
            ["role_id", "organisation_id"],
            ["organisation_role.id", "organisation_role.organisation_id"],
            name="fk_role_permission_role_same_organisation",
        ),
        sa.ForeignKeyConstraint(
            ["role_id"],
            ["organisation_role.id"],
            name=op.f("fk_role_permission_role_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_role_permission")),
        comment="What each role can do",
    )
    op.create_index(
        op.f("ix_role_permission_granted_by_membership_id"),
        "role_permission",
        ["granted_by_membership_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_role_permission_organisation_id"),
        "role_permission",
        ["organisation_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_role_permission_permission_id"),
        "role_permission",
        ["permission_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_role_permission_role_id"), "role_permission", ["role_id"], unique=False
    )
    op.create_index(
        "uq_role_permission_role_id_permission_id",
        "role_permission",
        ["role_id", "permission_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "team_invite",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column(
            "email", sa.String(length=200), nullable=False, comment="Who is invited"
        ),
        sa.Column(
            "role_id",
            sa.String(length=36),
            nullable=False,
            comment="Role the person gets when they accept",
        ),
        sa.Column(
            "token_hash",
            sa.String(length=200),
            nullable=False,
            comment="Hash of the invite link",
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'pending'"),
            nullable=False,
            comment="pending / accepted / cancelled / expired",
        ),
        sa.Column(
            "expires_at",
            sa.DateTime(timezone=True),
            nullable=False,
            comment="Link stops working after this",
        ),
        sa.Column(
            "invited_by",
            sa.String(length=36),
            nullable=True,
            comment="Who sent the invite",
        ),
        sa.Column(
            "accepted_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When the invite was accepted",
        ),
        sa.Column(
            "accepted_user_id",
            sa.String(length=36),
            nullable=True,
            comment="Account that accepted the invite",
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
        sa.CheckConstraint(
            "status IN ('pending', 'accepted', 'cancelled', 'expired')",
            name="ck_team_invite_status_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["accepted_user_id"],
            ["app_user.id"],
            name=op.f("fk_team_invite_accepted_user_id"),
        ),
        sa.ForeignKeyConstraint(
            ["invited_by"], ["app_user.id"], name=op.f("fk_team_invite_invited_by")
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_team_invite_organisation_id"),
        ),
        sa.ForeignKeyConstraint(
            ["role_id", "organisation_id"],
            ["organisation_role.id", "organisation_role.organisation_id"],
            name="fk_team_invite_role_same_organisation",
        ),
        sa.ForeignKeyConstraint(
            ["role_id"], ["organisation_role.id"], name=op.f("fk_team_invite_role_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_team_invite")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_team_invite_token_hash")),
        comment="Invites to join an organisation",
    )
    op.create_index(
        op.f("ix_team_invite_accepted_user_id"),
        "team_invite",
        ["accepted_user_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_team_invite_invited_by"), "team_invite", ["invited_by"], unique=False
    )
    op.create_index(
        op.f("ix_team_invite_organisation_id"),
        "team_invite",
        ["organisation_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_team_invite_role_id"), "team_invite", ["role_id"], unique=False
    )
    op.create_index(
        "uq_team_invite_organisation_id_email",
        "team_invite",
        ["organisation_id", sa.text("lower(email)")],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL AND status = 'pending'"),
    )


def downgrade() -> None:
    op.drop_table("team_invite")
    op.drop_table("role_permission")
    op.drop_table("organisation_settings")
    op.drop_table("membership_role")
    op.drop_table("membership_module")
    op.drop_table("user_session")
    op.drop_table("permission")
    op.drop_table("organisation_status_event")
    op.drop_table("organisation_role")
    op.drop_table("organisation_module")
    op.drop_table("membership")
    op.drop_table("audit_event")
    op.drop_table("organisation")
    op.drop_table("app_user")
    op.drop_table("access_module")
