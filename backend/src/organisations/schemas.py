from datetime import datetime
from typing import Annotated, Literal
from zoneinfo import available_timezones

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
)

from src.auth.schemas import (
    EmailAddress,
    LinkToken,
    NewPassword,
    PersonName,
    RoleSummary,
)
from src.organisations.constants import InviteStatus, MembershipStatus
from src.schemas import IdStr

OrganisationName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]
Industry = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]


def _clean_optional(value: object) -> object:
    """An empty form field means that there is no value."""
    if isinstance(value, str):
        return value.strip() or None
    return value


def _clean_website(value: object) -> object:
    """Accept `example.com`. The result always starts with http, so it is safe as a link."""
    value = _clean_optional(value)
    if isinstance(value, str) and "://" not in value:
        return f"https://{value}"
    return value


Website = Annotated[
    Annotated[str, StringConstraints(max_length=200, pattern=r"^https?://[^\s/]\S*$")]
    | None,
    BeforeValidator(_clean_website),
]
Phone = Annotated[
    Annotated[str, StringConstraints(max_length=40, pattern=r"^\+?[0-9 ().-]{5,}$")]
    | None,
    BeforeValidator(_clean_optional),
]
RoleName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
]
RoleDescription = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=1000)
]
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


class OrganisationDetails(BaseModel):
    """What is known about a company when it joins."""

    organisation_name: OrganisationName
    industry: Industry = ""
    website: Website = Field(default=None, examples=["https://example.com"])
    phone: Phone = Field(default=None, examples=["+91 98765 43210"])


class RegisterRequest(OrganisationDetails):
    name: PersonName = Field(description="The person who becomes the owner")
    email: EmailAddress
    password: NewPassword


class InvitePreviewRequest(BaseModel):
    token: LinkToken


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
    token: LinkToken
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
    email_sent: bool = Field(
        default=False, description="False: tell the admin to copy the link or renew it"
    )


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
    website: str | None
    phone: str | None
    brand_colour: str
    timezone: str
    locale: str


class OrganisationUpdate(BaseModel):
    """Every field is optional. Only `website` and `phone` may be null, to clear them."""

    name: OrganisationName | None = None
    industry: Industry | None = None
    website: Website = None
    phone: Phone = None
    brand_colour: (
        Annotated[str, StringConstraints(pattern=r"^#[0-9a-fA-F]{6}$")]
        | Literal[""]
        | None
    ) = Field(default=None, examples=["#1A73E8"])
    timezone: str | None = Field(default=None, examples=["Asia/Kolkata"])
    locale: (
        Annotated[str, StringConstraints(pattern=r"^[a-z]{2,3}(-[A-Z]{2})?$")] | None
    ) = Field(default=None, examples=["en-IN"])

    _not_null = field_validator(
        "name", "industry", "brand_colour", "timezone", "locale", mode="before"
    )(reject_null)

    @field_validator("timezone")
    @classmethod
    def _known_timezone(cls, value: str) -> str:
        if value not in available_timezones():
            raise ValueError("Must be an IANA timezone, such as Asia/Kolkata.")
        return value


class TransferOwnershipRequest(BaseModel):
    member_id: IdStr = Field(description="Membership ID of the new owner")
