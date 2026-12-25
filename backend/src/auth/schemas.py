from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    StringConstraints,
)

from src.auth.constants import PASSWORD_MAX_LENGTH, PASSWORD_MIN_LENGTH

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
    password: ExistingPassword


class ChangePasswordRequest(BaseModel):
    current_password: ExistingPassword
    new_password: NewPassword


class ProfileUpdate(BaseModel):
    """The only thing people can change about themselves here."""

    name: PersonName = Field(description="Full name", examples=["Asha Example"])


class ForgotPasswordRequest(BaseModel):
    email: EmailAddress


class ResetPasswordRequest(BaseModel):
    token: LinkToken
    new_password: NewPassword


class PlatformAdminCreate(BaseModel):
    name: PersonName
    email: EmailAddress
    password: NewPassword


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    email: str
    is_platform_admin: bool


class OrganisationSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str


class RoleSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    code: str | None = Field(description="Null for a custom role")
    name: str


class ModuleSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str = Field(examples=["campaigns"])
    name: str = Field(examples=["Jobs"])


class CurrentUserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user: UserRead
    organisation: OrganisationSummary | None = Field(
        description="Null for a platform admin"
    )
    is_owner: bool
    roles: list[RoleSummary]
    modules: list[ModuleSummary] = Field(
        description="Modules this person can use, in menu order"
    )
    permissions: list[str] = Field(
        description="Allowed actions as `module.action`",
        examples=[["campaigns.read", "campaigns.create"]],
    )
