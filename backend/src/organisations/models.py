from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.models import ID_LENGTH, AuditedBase


class Organisation(AuditedBase):
    __tablename__ = "organisation"
    __table_args__ = (
        CheckConstraint(
            "status IN ('invited', 'active', 'inactive')",
            name="ck_organisation_status_allowed",
        ),
        CheckConstraint(
            "join_method IN ('request', 'platform_invite')",
            name="ck_organisation_join_method_allowed",
        ),
        Index(
            "uq_organisation_slug",
            text("lower(slug)"),
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index("ix_organisation_status", "status"),
        {"comment": "Companies using Verviq"},
    )

    name: Mapped[str] = mapped_column(String(200), comment="Organisation name")
    slug: Mapped[str] = mapped_column(
        String(200), comment="Short name for web addresses"
    )
    industry: Mapped[str] = mapped_column(
        String(200), server_default=text("''"), comment="Type of business"
    )
    website: Mapped[str | None] = mapped_column(String(200), comment="Company website")
    phone: Mapped[str | None] = mapped_column(
        String(40), comment="Company phone number"
    )
    email: Mapped[str | None] = mapped_column(
        String(200), comment="Company contact email; never used to log in"
    )
    status: Mapped[str] = mapped_column(
        String(20),
        server_default=text("'invited'"),
        comment="invited (the owner has no password yet) / active / inactive",
    )
    join_method: Mapped[str] = mapped_column(
        String(20),
        server_default=text("'request'"),
        comment="request / platform_invite",
    )
    brand_colour: Mapped[str] = mapped_column(
        String(20), server_default=text("''"), comment="Colour used in their workspace"
    )
    is_demo: Mapped[bool] = mapped_column(
        Boolean, server_default=text("false"), comment="Marks demo organisations"
    )


class Membership(AuditedBase):
    __tablename__ = "membership"
    __table_args__ = (
        UniqueConstraint("id", "organisation_id", name="uq_membership_id_organisation"),
        CheckConstraint(
            "status IN ('active', 'inactive')", name="ck_membership_status_allowed"
        ),
        Index(
            "uq_membership_organisation_id_user_id",
            "organisation_id",
            "user_id",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index(
            "uq_membership_organisation_id_owner",
            "organisation_id",
            unique=True,
            postgresql_where=text("is_owner AND deleted_at IS NULL"),
        ),
        {"comment": "Links a person to an organisation"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        index=True,
        comment="Owner organisation",
    )
    user_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("app_user.id"), index=True, comment="The person"
    )
    status: Mapped[str] = mapped_column(
        String(20), server_default=text("'active'"), comment="active / inactive"
    )
    is_owner: Mapped[bool] = mapped_column(
        Boolean,
        server_default=text("false"),
        comment="The organisation's one owner; changes only by transfer",
    )


class OrganisationSettings(AuditedBase):
    __tablename__ = "organisation_settings"
    __table_args__ = (
        CheckConstraint(
            "recording_retention_days BETWEEN 1 AND 365",
            name="ck_organisation_settings_recording_retention_days",
        ),
        {"comment": "Settings for one organisation"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        unique=True,
        comment="One settings record per organisation",
    )
    timezone: Mapped[str] = mapped_column(
        String(64), server_default=text("'Asia/Kolkata'"), comment="IANA timezone"
    )
    locale: Mapped[str] = mapped_column(
        String(20), server_default=text("'en-IN'"), comment="Language and format"
    )
    retention_days: Mapped[int | None] = mapped_column(
        Integer, comment="Retention policy after approval"
    )
    recording_retention_days: Mapped[int | None] = mapped_column(
        Integer, comment="Days until a recording is deleted. Empty: the standard"
    )
    monitoring_defaults: Mapped[Any] = mapped_column(
        JSONB,
        server_default=text("'{}'::jsonb"),
        comment="Default proctoring settings (Phase 2)",
    )
    updated_by_membership_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("membership.id"),
        index=True,
        comment="Who changed settings",
    )


class OrganisationStatusEvent(AuditedBase):
    __tablename__ = "organisation_status_event"
    __table_args__ = (
        # pending and rejected are no longer used, but older history still has them
        CheckConstraint(
            "from_status IN ('pending', 'invited', 'active', 'inactive', 'rejected')",
            name="ck_organisation_status_event_from_status_allowed",
        ),
        CheckConstraint(
            "to_status IN ('pending', 'invited', 'active', 'inactive', 'rejected')",
            name="ck_organisation_status_event_to_status_allowed",
        ),
        {"comment": "History of approvals, rejections and deactivations"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        index=True,
        comment="Owner organisation",
    )
    from_status: Mapped[str | None] = mapped_column(
        String(20), comment="pending / invited / active / inactive / rejected"
    )
    to_status: Mapped[str] = mapped_column(
        String(20), comment="pending / invited / active / inactive / rejected"
    )
    reason: Mapped[str] = mapped_column(
        Text,
        server_default=text("''"),
        comment="Why it changed, such as the reason for rejection",
    )
    actor_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("app_user.id"),
        index=True,
        comment="Who changed it; empty for the first request",
    )


class TeamInvite(AuditedBase):
    __tablename__ = "team_invite"
    __table_args__ = (
        ForeignKeyConstraint(
            ["role_id", "organisation_id"],
            ["organisation_role.id", "organisation_role.organisation_id"],
            name="fk_team_invite_role_same_organisation",
        ),
        CheckConstraint(
            "status IN ('pending', 'accepted', 'cancelled', 'expired')",
            name="ck_team_invite_status_allowed",
        ),
        Index(
            "uq_team_invite_organisation_id_email",
            "organisation_id",
            text("lower(email)"),
            unique=True,
            postgresql_where=text("deleted_at IS NULL AND status = 'pending'"),
        ),
        {"comment": "Invites to join an organisation"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        index=True,
        comment="Owner organisation",
    )
    email: Mapped[str] = mapped_column(String(200), comment="Who is invited")
    name: Mapped[str | None] = mapped_column(
        String(200), comment="Full name, given when an owner is invited"
    )
    phone: Mapped[str | None] = mapped_column(
        String(40), comment="Contact number, given when an owner is invited"
    )
    role_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation_role.id"),
        index=True,
        comment="Role the person gets when they accept",
    )
    disabled_modules: Mapped[list[str]] = mapped_column(
        JSONB,
        server_default=text("'[]'::jsonb"),
        comment="IDs of modules switched off for this person when they accept",
    )
    token_hash: Mapped[str] = mapped_column(
        String(200), unique=True, comment="Hash of the invite link"
    )
    status: Mapped[str] = mapped_column(
        String(20),
        server_default=text("'pending'"),
        comment="pending / accepted / cancelled / expired",
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), comment="Link stops working after this"
    )
    invited_by: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("app_user.id"),
        index=True,
        comment="Who sent the invite",
    )
    accepted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When the invite was accepted"
    )
    accepted_user_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("app_user.id"),
        index=True,
        comment="Account that accepted the invite",
    )


class AccessModule(AuditedBase):
    __tablename__ = "access_module"
    __table_args__ = ({"comment": "Fixed list of modules"},)

    code: Mapped[str] = mapped_column(
        String(80), unique=True, comment="Stable module key e.g. campaigns"
    )
    name: Mapped[str] = mapped_column(String(120), comment="Display label")
    description: Mapped[str | None] = mapped_column(Text, comment="Module purpose")
    is_core: Mapped[bool] = mapped_column(
        Boolean,
        server_default=text("false"),
        comment="Core modules are always on: dashboard, team, settings",
    )
    position: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), comment="Order in the menu"
    )


class Permission(AuditedBase):
    __tablename__ = "permission"
    __table_args__ = ({"comment": "Fixed list of actions in each module"},)

    module_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("access_module.id"),
        index=True,
        comment="Module owning permission",
    )
    code: Mapped[str] = mapped_column(
        String(120), unique=True, comment="Stable code e.g. campaigns.read"
    )
    description: Mapped[str | None] = mapped_column(
        Text, comment="Meaning of this action"
    )


class OrganisationModule(AuditedBase):
    __tablename__ = "organisation_module"
    __table_args__ = (
        Index(
            "uq_organisation_module_organisation_id_module_id",
            "organisation_id",
            "module_id",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        {"comment": "Which modules an organisation has"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        index=True,
        comment="Owner organisation",
    )
    module_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("access_module.id"),
        index=True,
        comment="The module",
    )
    is_enabled: Mapped[bool] = mapped_column(
        Boolean, server_default=text("false"), comment="No row or false means off"
    )


class OrganisationRole(AuditedBase):
    __tablename__ = "organisation_role"
    __table_args__ = (
        UniqueConstraint(
            "id", "organisation_id", name="uq_organisation_role_id_organisation"
        ),
        Index(
            "uq_organisation_role_organisation_id_name",
            "organisation_id",
            text("lower(name)"),
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index(
            "uq_organisation_role_organisation_id_code",
            "organisation_id",
            "code",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        {"comment": "Roles inside one organisation"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        index=True,
        comment="Role owner",
    )
    code: Mapped[str | None] = mapped_column(
        String(40),
        comment="organisation_admin / recruiter / member; empty for custom roles",
    )
    name: Mapped[str] = mapped_column(
        String(120), comment="Unique name within organisation"
    )
    description: Mapped[str | None] = mapped_column(Text, comment="Role purpose")
    is_system: Mapped[bool] = mapped_column(
        Boolean,
        server_default=text("false"),
        comment="Protect built-in roles from deletion",
    )


class RolePermission(AuditedBase):
    __tablename__ = "role_permission"
    __table_args__ = (
        ForeignKeyConstraint(
            ["role_id", "organisation_id"],
            ["organisation_role.id", "organisation_role.organisation_id"],
            name="fk_role_permission_role_same_organisation",
        ),
        Index(
            "uq_role_permission_role_id_permission_id",
            "role_id",
            "permission_id",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        {"comment": "What each role can do"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        index=True,
        comment="Tenant scope; enforce same tenant as role",
    )
    role_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation_role.id"),
        index=True,
        comment="Organisation-specific role",
    )
    permission_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("permission.id"),
        index=True,
        comment="Granted module action",
    )
    granted_by_membership_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("membership.id"),
        index=True,
        comment="Who changed permission",
    )


class MembershipRole(AuditedBase):
    __tablename__ = "membership_role"
    __table_args__ = (
        ForeignKeyConstraint(
            ["role_id", "organisation_id"],
            ["organisation_role.id", "organisation_role.organisation_id"],
            name="fk_membership_role_role_same_organisation",
        ),
        ForeignKeyConstraint(
            ["membership_id", "organisation_id"],
            ["membership.id", "membership.organisation_id"],
            name="fk_membership_role_membership_same_organisation",
        ),
        Index(
            "uq_membership_role_membership_id_role_id",
            "membership_id",
            "role_id",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        {"comment": "Which roles a member has"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        index=True,
        comment="Tenant scope for composite constraints",
    )
    membership_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("membership.id"),
        index=True,
        comment="Active membership",
    )
    role_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation_role.id"),
        index=True,
        comment="Role in the same organisation",
    )
    assigned_by_membership_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("membership.id"),
        index=True,
        comment="Who assigned role",
    )


class MembershipModule(AuditedBase):
    __tablename__ = "membership_module"
    __table_args__ = (
        ForeignKeyConstraint(
            ["membership_id", "organisation_id"],
            ["membership.id", "membership.organisation_id"],
            name="fk_membership_module_membership_same_organisation",
        ),
        Index(
            "uq_membership_module_membership_id_module_id",
            "membership_id",
            "module_id",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        {"comment": "Switches a module off for one member"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        index=True,
        comment="Owner organisation",
    )
    membership_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("membership.id"), index=True, comment="The member"
    )
    module_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("access_module.id"),
        index=True,
        comment="The module",
    )
    is_enabled: Mapped[bool] = mapped_column(
        Boolean,
        server_default=text("false"),
        comment="No row means follow the role; false means off. Can never add access",
    )
