from datetime import datetime
from typing import Annotated, Literal
from zoneinfo import available_timezones

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    StringConstraints,
    field_validator,
)

from src.auth.schemas import EmailAddress, NewPassword, PersonName, RoleSummary
from src.organisations.constants import InviteStatus, MembershipStatus
from src.schemas import IdStr

OrganisationName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]
Industry = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]
RoleName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
]
RoleDescription = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=1000)
]
InviteToken = Annotated[SecretStr, Field(min_length=20, max_length=200)]
ModuleCodes = Annotated[
    list[str], Field(max_length=100, examples=[["campaigns", "candidates"]])
]
PermissionCodes = Annotated[
    list[str], Field(max_length=500, examples=[["campaigns.read", "campaigns.create"]])
]


def reject_null(value: object) -> object:
    """For PATCH: a field may be left out, but these columns cannot be null."""
    if value is None:
        raise ValueError("Must not be null.")
    return value


# Joining


class RegisterRequest(BaseModel):
    name: PersonName = Field(description="The person who becomes the owner")
    email: EmailAddress
    password: NewPassword
    organisation_name: OrganisationName
    industry: Industry = ""


class InvitePreviewRequest(BaseModel):
    token: InviteToken


class InvitePreview(BaseModel):
    organisation_name: str
    email: str
    role_name: str
    is_owner: bool = Field(
        description="True when this person will own the organisation"
    )
    has_account: bool = Field(
        description="True: ask for the existing password. False: ask for a name and a "
        "new password"
    )
    expires_at: datetime


class InviteAcceptRequest(BaseModel):
    token: InviteToken
    name: PersonName | None = Field(
        default=None, description="Required for a new account, otherwise ignored"
    )
    password: NewPassword = Field(
        description="New password, or the existing one if the email has an account"
    )


# Members


class MemberRead(BaseModel):
    id: str = Field(description="Membership ID; use it in the member APIs")
    user_id: str
    name: str
    email: str
    status: str
    is_owner: bool
    roles: list[RoleSummary]
    disabled_modules: list[str] = Field(
        description="Codes of modules switched off for this person"
    )
    joined_at: datetime


class MemberUpdate(BaseModel):
    status: MembershipStatus


class MemberModulesUpdate(BaseModel):
    disabled_modules: ModuleCodes = Field(
        description="The full list to keep off. Modules left out follow the role"
    )


class MemberRolesUpdate(BaseModel):
    role_ids: list[IdStr] = Field(
        min_length=1, max_length=20, description="The full list of roles"
    )


# Invites


class InviteCreate(BaseModel):
    email: EmailAddress
    role_id: IdStr
    disabled_modules: ModuleCodes = Field(
        default=[], description="Codes of modules this person should not have"
    )


class InviteRead(BaseModel):
    id: str
    email: str
    role: RoleSummary
    disabled_modules: list[str]
    status: InviteStatus
    invited_by_name: str | None
    expires_at: datetime
    created_at: datetime


class InviteLink(BaseModel):
    invite_id: str
    invite_link: str = Field(description="Shown only in this answer; it is not stored")
    expires_at: datetime


# Roles


class RoleRead(BaseModel):
    id: str
    code: str | None = Field(description="Null for a custom role")
    name: str
    description: str | None
    is_system: bool = Field(description="A starter role, which cannot be changed")
    permissions: list[str]
    member_count: int


class RoleCreate(BaseModel):
    name: RoleName
    description: RoleDescription | None = None
    permissions: PermissionCodes = Field(min_length=1)


class RoleUpdate(BaseModel):
    name: RoleName | None = Field(default=None, description="Cannot be null")
    description: RoleDescription | None = None

    _name_not_null = field_validator("name", mode="before")(reject_null)


class RolePermissionsUpdate(BaseModel):
    permissions: PermissionCodes = Field(
        min_length=1, description="The full list of permissions"
    )


class PermissionOption(BaseModel):
    code: str
    description: str | None
    can_give: bool = Field(
        description="False when the logged-in person does not have it"
    )


class ModuleOption(BaseModel):
    code: str
    name: str
    permissions: list[PermissionOption]


class AccessOptions(BaseModel):
    modules: list[ModuleOption] = Field(
        description="Modules that are on for the organisation, in menu order"
    )


# Organisation


class OrganisationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    slug: str
    industry: str
    brand_colour: str
    timezone: str
    locale: str


class OrganisationUpdate(BaseModel):
    """Every field is optional, but none may be null."""

    name: OrganisationName | None = None
    industry: Industry | None = None
    brand_colour: (
        Annotated[str, StringConstraints(pattern=r"^#[0-9a-fA-F]{6}$")]
        | Literal[""]
        | None
    ) = Field(default=None, examples=["#1A73E8"])
    timezone: str | None = Field(default=None, examples=["Asia/Kolkata"])
    locale: (
        Annotated[str, StringConstraints(pattern=r"^[a-z]{2,3}(-[A-Z]{2})?$")] | None
    ) = Field(default=None, examples=["en-IN"])

    _not_null = field_validator("*", mode="before")(reject_null)

    @field_validator("timezone")
    @classmethod
    def _known_timezone(cls, value: str) -> str:
        if value not in available_timezones():
            raise ValueError("Must be an IANA timezone, such as Asia/Kolkata.")
        return value


class TransferOwnershipRequest(BaseModel):
    member_id: IdStr = Field(description="Membership ID of the new owner")
