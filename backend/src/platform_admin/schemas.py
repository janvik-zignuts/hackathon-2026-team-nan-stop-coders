from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from src.billing.schemas import PlanRead
from src.organisations.constants import JoinMethod, OrganisationStatus
from src.organisations.schemas import (
    AdminDetails,
    MemberRead,
    ModuleCodes,
    OrganisationDetails,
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
    plan: PlanRead | None = Field(description="Current plan; null if it has none")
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
