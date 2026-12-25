from datetime import datetime
from typing import Annotated, Any

from pydantic import BaseModel, Field, StringConstraints, field_validator

from src.auth.schemas import EmailAddress, PersonName
from src.billing.schemas import AdminOrder, PlanGrant, PlanRead
from src.organisations.constants import JoinMethod, OrganisationStatus
from src.organisations.schemas import (
    AdminDetails,
    MemberRead,
    ModuleCodes,
    OrganisationDetails,
    RequiredPhone,
    reject_null,
)

EnabledModules = Annotated[
    ModuleCodes,
    Field(
        description="Codes of the modules to switch on; all others go off. Core modules "
        "are always on and can be left out"
    ),
]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)]


class OwnerRead(BaseModel):
    name: str = Field(description="Full name of the owner")
    email: str = Field(description="Login email of the owner")
    phone: str | None = Field(description="Their contact number; null if not set")


class OwnerUpdate(BaseModel):
    name: PersonName | None = Field(default=None, description="Cannot be null")
    email: EmailAddress | None = Field(
        default=None,
        description="New login email. A change logs the owner out everywhere. Cannot be "
        "null",
    )
    phone: RequiredPhone | None = Field(default=None, description="Cannot be null")

    _not_null = field_validator("name", "email", "phone", mode="before")(reject_null)


class OrganisationListItem(BaseModel):
    id: str = Field(description="Organisation ID, a UUID as text")
    name: str = Field(description="Organisation name")
    industry: str = Field(description="Type of business; may be empty")
    status: OrganisationStatus = Field(
        description="`invited`: the owner has not set a password yet. `inactive`: "
        "switched off"
    )
    join_method: JoinMethod = Field(
        description="`request`: the company registered itself. `platform_invite`: "
        "Verviq invited it"
    )
    owner: OwnerRead | None = Field(
        description="Null while an invited owner has not joined yet"
    )
    created_at: datetime = Field(description="When it registered or was invited")


class OrganisationModuleRead(BaseModel):
    code: str = Field(description="Stable module key")
    name: str = Field(description="Label to show in the menu")
    is_core: bool = Field(description="Always on")
    is_enabled: bool = Field(
        description="True when the organisation can use this module"
    )


class StatusEventRead(BaseModel):
    from_status: str | None = Field(
        description="Status before the change; null for the first one"
    )
    to_status: str = Field(description="Status after the change")
    reason: str = Field(description="Why it changed; empty if no reason was given")
    actor_name: str | None = Field(description="Null when a company registers itself")
    created_at: datetime = Field(description="When the status changed")


class OrganisationDetail(OrganisationListItem):
    website: str | None = Field(description="Company website; null if not set")
    phone: str | None = Field(description="Company phone number; null if not set")
    email: str | None = Field(description="Company contact email; null if not set")
    credits_left: int = Field(description="Credits that can be used now")
    plan: PlanRead | None = Field(
        description="Plan of the newest running credits; null if there are none"
    )
    invited_email: str | None = Field(
        description="Who the open owner invite is for, while the status is `invited`"
    )
    invited_name: str | None = Field(
        description="Name of the invited owner; null when there is no open invite"
    )
    invited_phone: str | None = Field(
        description="Contact number of the invited owner; null if not known"
    )
    members: list[MemberRead] = Field(
        description="The first 100 members by name; use an ID to transfer ownership"
    )
    modules: list[OrganisationModuleRead] = Field(
        description="Every module, with whether it is on for this organisation"
    )
    status_history: list[StatusEventRead] = Field(description="Newest first")


class OrganisationInvite(BaseModel):
    organisation: OrganisationDetails = Field(description="The company")
    admin: AdminDetails = Field(
        description="The person who becomes the owner. Only this email gets the invite"
    )
    modules: EnabledModules
    plan: PlanGrant = Field(
        default_factory=PlanGrant,
        description="The plan they start with. Left out: the Free plan. Credits start "
        "when the owner sets a password",
    )


class OrganisationInvited(BaseModel):
    organisation_id: str = Field(description="ID of the new organisation")
    invite_link: str = Field(description="Shown only in this answer; it is not stored")
    expires_at: datetime = Field(description="When the link stops working")
    email_sent: bool = Field(
        description="False: tell the admin to copy the link or renew it"
    )


class ModulesUpdate(BaseModel):
    modules: EnabledModules


class DeactivateRequest(BaseModel):
    reason: Reason = Field(
        default="", description="Why it is switched off; saved in the status history"
    )


class PaymentRecorded(BaseModel):
    order: AdminOrder
    email_sent: bool = Field(
        description="A company without a login got the link to set a password; others "
        "got a receipt. False: the email was not sent"
    )
    set_password_link: str | None = Field(
        description="Only for a company without a login. Shown only in this answer"
    )


class PlanGiven(BaseModel):
    order: AdminOrder | None = Field(description="Null for the Free plan")
    email_sent: bool | None = Field(
        description="Whether the owner got a new link to set a password. Null when the "
        "owner has a login: nothing is sent then"
    )
    organisation: OrganisationDetail


# Users


class UserOrganisation(BaseModel):
    id: str
    name: str
    is_owner: bool
    member_status: str = Field(
        description="`inactive`: their own organisation switched them off"
    )


class UserItem(BaseModel):
    id: str = Field(description="Account ID")
    name: str
    email: str
    phone: str | None
    is_active: bool = Field(description="False: cannot log in anywhere")
    is_platform_admin: bool
    organisation: UserOrganisation | None = Field(
        description="Null for platform admins and people whose organisation is gone"
    )
    last_login_at: datetime | None
    created_at: datetime


class UserDetail(UserItem):
    roles: list[str] = Field(description="Names of their roles in the organisation")
    locked_until: datetime | None = Field(
        description="Login is blocked until then after too many wrong passwords"
    )


# Overview


class OrganisationCounts(BaseModel):
    invited: int = 0
    active: int = 0
    inactive: int = 0


class PlatformOverview(BaseModel):
    organisations: OrganisationCounts
    users: int = Field(description="Active accounts, without platform admins")
    revenue_this_month_minor: int = Field(
        description="Received by payment day minus refunds of this month, in paise"
    )
    revenue_total_minor: int = Field(description="Received minus refunds, in paise")
    currency: str
    credits_sold: int = Field(description="Credits of all orders that were paid")
    credits_used: int = Field(description="Interviews that were started")
    payments_to_check: int = Field(description="Customers who reported a payment")
    orders_awaiting_payment: int = Field(description="Not overdue")
    orders_overdue: int
    organisations_ending_soon: int = Field(
        description="Organisations with unused credits that end within 7 days"
    )


# Audit log


class AuditEventRead(BaseModel):
    id: str
    action: str = Field(examples=["payment.recorded"])
    actor_name: str = Field(description="Name at that time, `system` or `customer`")
    organisation_id: str | None
    organisation_name: str | None
    entity_type: str = Field(description="What changed", examples=["payment"])
    entity_id: str
    before: Any | None = Field(description="Old values; null when nothing was there")
    after: Any | None = Field(description="New values")
    created_at: datetime
