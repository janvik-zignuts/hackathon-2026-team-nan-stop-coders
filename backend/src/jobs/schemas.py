from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated, Self

from fastapi import Query
from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    Field,
    StringConstraints,
    model_validator,
)

from src.jobs.constants import (
    DEPARTMENT_MAX_LENGTH,
    DESCRIPTION_MAX_LENGTH,
    MAX_EXPERIENCE,
    MAX_OPENINGS,
    TITLE_MAX_LENGTH,
    CampaignJobStatus,
    EmploymentType,
    JobMessage,
    JobStatus,
)
from src.schemas import IdStr


def _remove_null_characters(value: object) -> object:
    # PostgreSQL cannot save them, and text pasted from a PDF can hold some
    return value.replace("\x00", "") if isinstance(value, str) else value


# The same rounding as the column, so an unchanged value is not seen as a change
Years = Annotated[
    Decimal,
    Field(ge=0, le=MAX_EXPERIENCE),
    AfterValidator(lambda value: value.quantize(Decimal("0.1"), ROUND_HALF_UP)),
]


SetupJobId = Annotated[
    IdStr | None,
    Query(
        description="The job whose setup is meant. It can be left out when the campaign "
        "has one job"
    ),
]


class JobBrief(BaseModel):
    job_id: str
    title: str = Field(description="Can be empty while a draft")


class JobDetails(JobBrief):
    description: str = Field(description="Plain text. Never show it as HTML")
    department: str
    employment_type: EmploymentType | None
    experience_min: float | None = Field(description="Years")
    experience_max: float | None = Field(description="Years")
    openings: int = Field(description="People to hire for this job in this campaign")


class CampaignJobRead(JobDetails):
    status: CampaignJobStatus = Field(
        description="`inactive`: nobody new can apply for it in this campaign"
    )
    job_status: JobStatus
    can_edit: bool = Field(
        description="False when someone applied for the job or another campaign uses "
        "it. Openings and status can still change"
    )


class JobCount(JobBrief):
    applied: int = Field(description="People who applied for this job here")


class CampaignJobInput(BaseModel):
    """One job of a campaign. Without `job_id` a new job is created."""

    job_id: IdStr | None = Field(
        default=None,
        description="A job that already exists, from this or another campaign. Then "
        "send only the details that changed",
    )
    title: Annotated[
        str,
        StringConstraints(strip_whitespace=True, max_length=TITLE_MAX_LENGTH),
        BeforeValidator(_remove_null_characters),
    ] = ""
    description: Annotated[
        str,
        StringConstraints(max_length=DESCRIPTION_MAX_LENGTH),
        BeforeValidator(_remove_null_characters),
    ] = ""
    department: Annotated[
        str,
        StringConstraints(strip_whitespace=True, max_length=DEPARTMENT_MAX_LENGTH),
        BeforeValidator(_remove_null_characters),
    ] = ""
    employment_type: EmploymentType | None = None
    experience_min: Years | None = None
    experience_max: Years | None = None
    openings: Annotated[int, Field(ge=1, le=MAX_OPENINGS)] = Field(
        default=1, description="For this campaign"
    )
    status: CampaignJobStatus = CampaignJobStatus.ACTIVE

    @model_validator(mode="after")
    def _check_experience(self) -> Self:
        low, high = self.experience_min, self.experience_max
        if low is not None and high is not None and high < low:
            raise ValueError(JobMessage.EXPERIENCE_ORDER)
        return self
