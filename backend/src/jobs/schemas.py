from collections.abc import Sequence
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated, Self

from fastapi import Query
from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from src.campaigns.constants import SkillNeed
from src.jobs.constants import (
    DEPARTMENT_MAX_LENGTH,
    DESCRIPTION_MAX_LENGTH,
    INDUSTRY_MAX_LENGTH,
    MAX_EXPERIENCE,
    MAX_JOB_SKILLS,
    MAX_OPENINGS,
    MAX_REQUIREMENTS,
    REQUIREMENT_MAX_LENGTH,
    SKILL_NAME_MAX_LENGTH,
    TITLE_MAX_LENGTH,
    TITLE_MIN_LENGTH,
    CampaignJobStatus,
    EmploymentType,
    JobInputMessage,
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


Industry = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=INDUSTRY_MAX_LENGTH),
    BeforeValidator(_remove_null_characters),
]
Requirement = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=REQUIREMENT_MAX_LENGTH
    ),
    BeforeValidator(_remove_null_characters),
]
Requirements = Annotated[
    list[Requirement],
    Field(
        max_length=MAX_REQUIREMENTS,
        description="What a person must have. AI makes these must-have skills",
    ),
]


class JobBrief(BaseModel):
    job_id: str
    title: str = Field(description="Can be empty while a draft")


class JobDetails(JobBrief):
    description: str = Field(description="Plain text. Never show it as HTML")
    industry: str = Field(description="Can be empty")
    requirements: list[str] = Field(description="What a person must have")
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
    can_edit_title: bool = Field(
        description="True also after someone applied. False when another campaign uses "
        "the job"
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
    industry: Industry = Field(
        default="", description="AI uses the organisation's industry when it is empty"
    )
    requirements: Requirements = []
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


SkillName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=SKILL_NAME_MAX_LENGTH
    ),
    BeforeValidator(_remove_null_characters),
]


class JobSkillInput(BaseModel):
    name: SkillName
    need: SkillNeed = Field(
        default=SkillNeed.REQUIRED,
        description="A required skill counts twice in the resume match",
    )


class JobSkillRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    need: SkillNeed


def _check_skills(skills: Sequence[JobSkillInput]) -> None:
    names = [skill.name.casefold() for skill in skills]
    if len(set(names)) != len(names):
        raise ValueError(JobInputMessage.SKILL_REPEATED)


JobSkills = Annotated[
    list[JobSkillInput],
    Field(
        max_length=MAX_JOB_SKILLS,
        description="In the order to show them. Used for people added without a "
        "campaign; a campaign keeps its own skills for each of its jobs",
    ),
]


class JobCreate(BaseModel):
    """A job created on its own, to add people to it without a campaign."""

    title: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            min_length=TITLE_MIN_LENGTH,
            max_length=TITLE_MAX_LENGTH,
        ),
        BeforeValidator(_remove_null_characters),
    ]
    description: Annotated[
        str,
        StringConstraints(max_length=DESCRIPTION_MAX_LENGTH),
        BeforeValidator(_remove_null_characters),
    ] = ""
    industry: Industry = Field(
        default="", description="AI uses the organisation's industry when it is empty"
    )
    requirements: Requirements = []
    department: Annotated[
        str,
        StringConstraints(strip_whitespace=True, max_length=DEPARTMENT_MAX_LENGTH),
        BeforeValidator(_remove_null_characters),
    ] = ""
    employment_type: EmploymentType | None = None
    experience_min: Years | None = None
    experience_max: Years | None = None
    openings: Annotated[int, Field(ge=1, le=MAX_OPENINGS)] = 1
    status: JobStatus = Field(
        default=JobStatus.ACTIVE,
        description="`draft` or `active`. Only an active job takes new people",
    )
    skills: JobSkills = []

    @model_validator(mode="after")
    def _check(self) -> Self:
        low, high = self.experience_min, self.experience_max
        if low is not None and high is not None and high < low:
            raise ValueError(JobMessage.EXPERIENCE_ORDER)
        if self.status == JobStatus.CLOSED:
            raise ValueError(JobInputMessage.CLOSED_ON_CREATE)
        _check_skills(self.skills)
        return self


class JobUpdate(BaseModel):
    """Send only what changed. `skills`, when sent, replaces the whole list."""

    title: (
        Annotated[
            str,
            StringConstraints(
                strip_whitespace=True,
                min_length=TITLE_MIN_LENGTH,
                max_length=TITLE_MAX_LENGTH,
            ),
            BeforeValidator(_remove_null_characters),
        ]
        | None
    ) = None
    description: (
        Annotated[
            str,
            StringConstraints(max_length=DESCRIPTION_MAX_LENGTH),
            BeforeValidator(_remove_null_characters),
        ]
        | None
    ) = None
    industry: Industry | None = None
    requirements: Requirements | None = None
    department: (
        Annotated[
            str,
            StringConstraints(strip_whitespace=True, max_length=DEPARTMENT_MAX_LENGTH),
            BeforeValidator(_remove_null_characters),
        ]
        | None
    ) = None
    employment_type: EmploymentType | None = Field(
        default=None, description="`null` clears it"
    )
    experience_min: Years | None = Field(default=None, description="`null` clears it")
    experience_max: Years | None = Field(default=None, description="`null` clears it")
    openings: Annotated[int, Field(ge=1, le=MAX_OPENINGS)] | None = None
    status: JobStatus | None = Field(
        default=None, description="`closed`: nobody new can be added to the job"
    )
    skills: JobSkills | None = None

    @model_validator(mode="after")
    def _check(self) -> Self:
        # These columns cannot be empty, so an explicit null is refused
        for name in (
            "title",
            "description",
            "industry",
            "requirements",
            "department",
            "openings",
            "status",
        ):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name}: {JobInputMessage.NOT_NULL}")
        if "skills" in self.model_fields_set:
            if self.skills is None:
                raise ValueError(f"skills: {JobInputMessage.NOT_NULL}")
            _check_skills(self.skills)
        low, high = self.experience_min, self.experience_max
        if low is not None and high is not None and high < low:
            raise ValueError(JobMessage.EXPERIENCE_ORDER)
        return self


class JobListItem(BaseModel):
    id: str
    title: str
    department: str
    employment_type: EmploymentType | None
    experience_min: float | None = Field(description="Years")
    experience_max: float | None = Field(description="Years")
    openings: int
    status: JobStatus
    skill_count: int = Field(description="Skills of the job itself")
    active_applications: int = Field(
        description="People in progress for this job, from campaigns and added directly"
    )
    created_at: datetime


class JobRead(JobListItem):
    description: str = Field(description="Plain text. Never show it as HTML")
    industry: str = Field(description="Can be empty")
    requirements: list[str] = Field(description="What a person must have")
    skills: list[JobSkillRead]
    campaign_count: int = Field(description="Campaigns that hire for this job")
    can_edit_details: bool = Field(
        description="False when a campaign uses the job: its details then change in "
        "that campaign. Status, openings and skills can always change"
    )
