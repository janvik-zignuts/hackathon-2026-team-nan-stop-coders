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
from src.billing.constants import FREE_PLAN_CODE
from src.billing.schemas import OrderRead, PlanCode, PlanRead
from src.organisations.constants import (
    InviteStatus,
    MembershipStatus,
    RegistrationStep,
)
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
RequiredPhone = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, max_length=40, pattern=r"^\+?[0-9 ().-]{5,}$"
    ),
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
    """The company, separate from the person who manages it."""

    name: OrganisationName = Field(description="Company name")
    email: EmailAddress = Field(
        description="Company contact email. No link is sent here, and nobody logs in "
        "with it",
        examples=["contact@example.com"],
    )
    phone: RequiredPhone = Field(
        description="Company phone number", examples=["+91 98765 43210"]
    )
    industry: Industry = Field(default="", description="Type of business; may be empty")
    website: Website = Field(
        description="Company website; https:// is added when it is missing",
        default=None,
        examples=["https://example.com"],
    )


class AdminDetails(BaseModel):
    """The first admin of a company, who becomes its owner."""

    name: PersonName = Field(description="Full name", examples=["Asha Example"])
    email: EmailAddress = Field(
        description="Login email. The link to set the password is sent here",
        examples=["asha@example.com"],
    )
    phone: RequiredPhone = Field(
        description="The admin's own contact number", examples=["+91 98765 43211"]
    )


class RegisterRequest(BaseModel):
    organisation: OrganisationDetails = Field(description="The company")
    admin: AdminDetails = Field(description="The person who becomes the owner")
    plan_code: PlanCode = Field(
        default=FREE_PLAN_CODE,
        description="`code` from `GET /plans`. A paid plan is paid before the password",
        examples=["starter"],
    )


class OrganisationRegistered(BaseModel):
    next_step: RegistrationStep = Field(
        description="`set_password`: open `set_password_link`. `pay`: open "
        "`checkout_link`"
    )
    set_password_link: str | None = Field(
        default=None,
        description="Null while the plan must be paid first. It is the same link as in "
        "the email, is shown only in this answer, and works once",
    )
    expires_at: datetime | None = Field(
        default=None, description="When the link to set a password stops working"
    )
    checkout_link: str | None = Field(
        default=None,
        description="The payment page; only for a paid plan. Also emailed. Works for "
        "30 days",
    )
    order: OrderRead | None = Field(default=None, description="Only for a paid plan")
    email_sent: bool = Field(
        description="False: the email was not sent, so the link here is the only way on"
    )


class InvitePreviewRequest(BaseModel):
    token: LinkToken = Field(description="Token from the invite link")


class InvitePreview(BaseModel):
    organisation_name: str = Field(description="Organisation the person is invited to")
    email: str = Field(description="Email the invite is for")
    name: str | None = Field(
        description="Name given for the owner; null for a team invite"
    )
    role_name: str = Field(description="Role the person gets when they accept")
    is_owner: bool = Field(
        description="True when this person will own the organisation"
    )
    has_account: bool = Field(
        description="True: ask for the existing password. False: ask for a new password, "
        "and for a name if `name` is null"
    )
    expires_at: datetime = Field(description="When the link stops working")


class InviteAcceptRequest(BaseModel):
    token: LinkToken = Field(description="Token from the invite link")
    name: PersonName | None = Field(
        default=None,
        description="Needed for a new account when the preview has no `name`. Replaces "
        "that name if sent; ignored for an existing account",
    )
    password: NewPassword = Field(
        description="New password, or the existing one if the email has an account"
    )


# Members


class MemberRead(BaseModel):
    id: str = Field(description="Membership ID; use it in the member APIs")
    user_id: str = Field(
        description="ID of the person's account; the member APIs do not use it"
    )
    name: str = Field(description="Full name")
    email: str = Field(description="Login email")
    status: str = Field(
        description="`active` or `inactive`; an inactive member cannot use the organisation"
    )
    is_owner: bool = Field(description="True for the organisation's one owner")
    roles: list[RoleSummary] = Field(description="Roles in this organisation")
    disabled_modules: list[str] = Field(
        description="Codes of modules switched off for this person"
    )
    joined_at: datetime = Field(description="When the person became a member")


class MemberUpdate(BaseModel):
    status: MembershipStatus = Field(
        description="`inactive` blocks the member; `active` lets them back in"
    )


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
    email: EmailAddress = Field(description="Who to invite")
    role_id: IdStr = Field(
        description="ID of the role the person gets when they accept"
    )
    disabled_modules: ModuleCodes = Field(
        default=[], description="Codes of modules this person should not have"
    )


class InviteRead(BaseModel):
    id: str = Field(description="Invite ID; use it to renew or cancel the invite")
    email: str = Field(description="Who is invited")
    role: RoleSummary = Field(description="Role the person gets when they accept")
    disabled_modules: list[str] = Field(
        description="Codes of modules this person will not have"
    )
    status: InviteStatus = Field(
        description="A pending invite shows as `expired` once `expires_at` has passed"
    )
    invited_by_name: str | None = Field(
        description="Who sent the invite; null if not known"
    )
    expires_at: datetime = Field(description="When the link stops working")
    created_at: datetime = Field(description="When the invite was first created")


class InviteLink(BaseModel):
    invite_id: str = Field(
        description="Invite ID; use it to renew or cancel the invite"
    )
    invite_link: str = Field(description="Shown only in this answer; it is not stored")
    expires_at: datetime = Field(description="When the link stops working")
    email_sent: bool = Field(
        default=False, description="False: tell the admin to copy the link or renew it"
    )


# Roles


class RoleRead(BaseModel):
    id: str = Field(description="Role ID, a UUID as text")
    code: str | None = Field(description="Null for a custom role")
    name: str = Field(description="Role name, unique in the organisation")
    description: str | None = Field(description="What the role is for; null if not set")
    is_system: bool = Field(
        description="A built-in role: only a label, it can be changed and deleted"
    )
    permissions: list[str] = Field(description="Allowed actions as `module.action`")
    member_count: int = Field(
        description="Members with this role, including inactive ones"
    )


class RoleCreate(BaseModel):
    name: RoleName = Field(description="Role name, unique in the organisation")
    description: RoleDescription | None = Field(
        default=None, description="What the role is for"
    )
    permissions: PermissionCodes = Field(
        description="Allowed actions as `module.action`; at least one", min_length=1
    )


class RoleUpdate(BaseModel):
    name: RoleName | None = Field(default=None, description="Cannot be null")
    description: RoleDescription | None = Field(
        default=None, description="What the role is for; null clears it"
    )

    _name_not_null = field_validator("name", mode="before")(reject_null)


class RolePermissionsUpdate(BaseModel):
    permissions: PermissionCodes = Field(
        min_length=1, description="The full list of permissions"
    )


class PermissionOption(BaseModel):
    code: str = Field(description="The action as `module.action`")
    description: str | None = Field(
        description="What the action allows; null if not described"
    )
    can_give: bool = Field(
        description="False when the logged-in person does not have it. Always true for "
        "the owner"
    )


class ModuleOption(BaseModel):
    code: str = Field(description="Stable module key")
    name: str = Field(description="Label to show in the menu")
    permissions: list[PermissionOption] = Field(
        description="Actions that exist in this module"
    )


class AccessOptions(BaseModel):
    modules: list[ModuleOption] = Field(
        description="Modules that are on for the organisation, in menu order"
    )


# Organisation


class OrganisationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str = Field(description="Organisation ID, a UUID as text")
    name: str = Field(description="Organisation name")
    slug: str = Field(description="Short name for web addresses, made from the name")
    industry: str = Field(description="Type of business; may be empty")
    website: str | None = Field(description="Company website; null if not set")
    phone: str | None = Field(description="Company phone number; null if not set")
    email: str | None = Field(description="Company contact email; null if not set")
    plan: PlanRead | None = Field(
        description="Plan of the newest running credits; null if there are none"
    )
    brand_colour: str = Field(
        description="Hex colour of their workspace; empty if not set"
    )
    timezone: str = Field(description="IANA timezone")
    locale: str = Field(description="Language and format, such as `en-IN`")
    recording_retention_days: int = Field(
        description="Days until an interview recording is deleted"
    )


class OrganisationDetailsUpdate(BaseModel):
    """Every field is optional. `website`, `email` and `phone` may be null, to clear them."""

    name: OrganisationName | None = Field(default=None, description="Organisation name")
    industry: Industry | None = Field(
        default=None, description="Type of business; may be empty"
    )
    website: Website = Field(
        default=None,
        description="Company website; https:// is added when it is missing; null clears it",
    )
    phone: Phone = Field(
        default=None, description="Company phone number; null clears it"
    )
    email: EmailAddress | None = Field(
        default=None, description="Company contact email; null clears it"
    )

    _details_not_null = field_validator("name", "industry", mode="before")(reject_null)


class OrganisationUpdate(OrganisationDetailsUpdate):
    """Also the workspace settings, which cannot be null."""

    brand_colour: (
        Annotated[str, StringConstraints(pattern=r"^#[0-9a-fA-F]{6}$")]
        | Literal[""]
        | None
    ) = Field(
        description="Hex colour of their workspace; an empty string clears it",
        default=None,
        examples=["#1A73E8"],
    )
    timezone: str | None = Field(
        description="IANA timezone", default=None, examples=["Asia/Kolkata"]
    )
    locale: (
        Annotated[str, StringConstraints(pattern=r"^[a-z]{2,3}(-[A-Z]{2})?$")] | None
    ) = Field(
        description="Language, with an optional country",
        default=None,
        examples=["en-IN"],
    )

    recording_retention_days: Annotated[int, Field(ge=1, le=365)] | None = Field(
        description="Days until an interview recording is deleted. It counts for "
        "recordings made from now on. Null: the standard of Verviq",
        default=None,
    )

    _not_null = field_validator("brand_colour", "timezone", "locale", mode="before")(
        reject_null
    )

    @field_validator("timezone")
    @classmethod
    def _known_timezone(cls, value: str) -> str:
        if value not in available_timezones():
            raise ValueError("Must be an IANA timezone, such as Asia/Kolkata.")
        return value


class TransferOwnershipRequest(BaseModel):
    member_id: IdStr = Field(description="Membership ID of the new owner")
