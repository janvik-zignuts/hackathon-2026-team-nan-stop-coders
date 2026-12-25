from typing import Annotated

from pydantic import (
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
NewPassword = Annotated[
    SecretStr,
    Field(min_length=PASSWORD_MIN_LENGTH, max_length=PASSWORD_MAX_LENGTH),
]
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
