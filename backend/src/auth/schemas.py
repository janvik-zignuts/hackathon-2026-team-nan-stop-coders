from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    StringConstraints,
)

from src.auth.constants import (
    PASSWORD_MAX_LENGTH,
    PASSWORD_MIN_LENGTH,
    LoginPortal,
)

EmailAddress = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_lower=True,
        max_length=200,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
    ),
]
PersonName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]


def _check_new_password(value: SecretStr) -> SecretStr:
    # Pydantic's own message for a secret speaks of "items", which users would not understand
    length = len(value.get_secret_value())
    if not PASSWORD_MIN_LENGTH <= length <= PASSWORD_MAX_LENGTH:
        raise ValueError(
            f"Must have {PASSWORD_MIN_LENGTH} to {PASSWORD_MAX_LENGTH} characters."
        )
    return value


NewPassword = Annotated[
    SecretStr,
    AfterValidator(_check_new_password),
    Field(
        json_schema_extra={
            "minLength": PASSWORD_MIN_LENGTH,
            "maxLength": PASSWORD_MAX_LENGTH,
        }
    ),
]
# The token from an invite or reset link
LinkToken = Annotated[SecretStr, Field(min_length=20, max_length=200)]
ExistingPassword = Annotated[
    SecretStr, Field(min_length=1, max_length=PASSWORD_MAX_LENGTH)
]


class LoginRequest(BaseModel):
    email: EmailAddress = Field(
        description="Upper and lower case are treated the same",
        examples=["asha@example.com"],
    )
    password: ExistingPassword = Field(description="The account's current password")
    portal: LoginPortal | None = Field(
        default=None,
        description="The login page. `platform`: only platform admins can log in. "
        "`organisation`: everyone else. Left out: not checked",
    )


class ChangePasswordRequest(BaseModel):
    current_password: ExistingPassword = Field(
        description="Checked before the password changes"
    )
    new_password: NewPassword = Field(description="Replaces the current password")


class ProfileUpdate(BaseModel):
    """The only thing people can change about themselves here."""

    name: PersonName = Field(description="Full name", examples=["Asha Example"])


class ForgotPasswordRequest(BaseModel):
    email: EmailAddress = Field(
        description="Email of the account; upper and lower case are treated the same"
    )


class ResetPasswordRequest(BaseModel):
    token: LinkToken = Field(description="Token from the password reset link")
    new_password: NewPassword = Field(description="Replaces the forgotten password")


class PlatformAdminCreate(BaseModel):
    name: PersonName
    email: EmailAddress
    password: NewPassword


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str = Field(description="User ID, a UUID as text")
    name: str = Field(description="Full name")
    email: str = Field(description="Login email, in small letters")
    is_platform_admin: bool = Field(description="True only for the Verviq team")


class OrganisationSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str = Field(description="Organisation ID, a UUID as text")
    name: str = Field(description="Organisation name")


class RoleSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str = Field(description="Role ID, a UUID as text")
    code: str | None = Field(description="Null for a custom role")
    name: str = Field(description="Role name, unique in the organisation")


class ModuleSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str = Field(description="Stable module key", examples=["campaigns"])
    name: str = Field(description="Label to show in the menu", examples=["Jobs"])


class CurrentUserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user: UserRead = Field(description="The logged-in person")
    organisation: OrganisationSummary | None = Field(
        description="Null for a platform admin"
    )
    is_owner: bool = Field(description="True when this person owns the organisation")
    roles: list[RoleSummary] = Field(description="Roles in this organisation")
    modules: list[ModuleSummary] = Field(
        description="Modules this person can use, in menu order"
    )
    permissions: list[str] = Field(
        description="Allowed actions as `module.action`",
        examples=[["campaigns.read", "campaigns.create"]],
    )
