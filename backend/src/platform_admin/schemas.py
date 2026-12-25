from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from src.auth.schemas import EmailAddress
from src.organisations.constants import JoinMethod, OrganisationStatus
from src.organisations.schemas import (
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
    name: str
    email: str


class OrganisationListItem(BaseModel):
    id: str
    name: str
    industry: str
    status: OrganisationStatus
    join_method: JoinMethod
    owner: OwnerRead | None = Field(
        description="Null while an invited owner has not joined yet"
    )
    created_at: datetime


class OrganisationModuleRead(BaseModel):
    code: str
    name: str
    is_core: bool = Field(description="Always on")
    is_enabled: bool


class StatusEventRead(BaseModel):
    from_status: str | None
    to_status: str
    reason: str
    actor_name: str | None = Field(description="Null for a company's own request")
    created_at: datetime


class OrganisationDetail(OrganisationListItem):
    website: str | None
    phone: str | None
    invited_email: str | None = Field(
        description="Who the open owner invite is for, while the status is `invited`"
    )
    members: list[MemberRead] = Field(
        description="The first 100 members by name; use an ID to transfer ownership"
    )
    modules: list[OrganisationModuleRead]
    status_history: list[StatusEventRead] = Field(description="Newest first")


class OrganisationInvite(OrganisationDetails):
    owner_email: EmailAddress
    modules: EnabledModules


class OrganisationInvited(BaseModel):
    organisation_id: str
    invite_link: str = Field(description="Shown only in this answer; it is not stored")
    expires_at: datetime
    email_sent: bool = Field(
        description="False: tell the admin to copy the link or renew it"
    )


class ModulesUpdate(BaseModel):
    modules: EnabledModules


class RejectRequest(BaseModel):
    reason: Annotated[Reason, StringConstraints(min_length=1)]


class DeactivateRequest(BaseModel):
    reason: Reason = ""
