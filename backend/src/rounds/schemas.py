from datetime import datetime
from typing import Annotated, Literal

from pydantic import (
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    Field,
    StringConstraints,
    field_validator,
)

from src.background_jobs import schemas as job_schemas
from src.background_jobs.constants import JobStatus
from src.campaigns.constants import StepKind
from src.campaigns.schemas import InterviewSetup, MissingItem, StepRead
from src.questions.schemas import InterviewQuestionRead, TestQuestionRead
from src.rounds.constants import (
    MAX_CRITERIA,
    REQUEST_MAX_LENGTH,
    FileType,
    SubmitAs,
)
from src.schemas import IdStr


def _remove_null_characters(value: object) -> object:
    # PostgreSQL cannot save them, and text pasted from a PDF can hold some
    return value.replace("\x00", "") if isinstance(value, str) else value


LongText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=5000),
    BeforeValidator(_remove_null_characters),
]
ShortText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=500),
    BeforeValidator(_remove_null_characters),
]
LoadedVersion = Annotated[
    AwareDatetime,
    Field(
        description="`campaign_updated_at` exactly as received. 409 when someone else "
        "saved in the meantime"
    ),
]


# Content of the rounds without questions


class Criterion(BaseModel):
    """One line of the scoring guide."""

    skill_id: IdStr = Field(description="A skill of this job")
    text: ShortText = Field(description="What to look for")
    marks: Annotated[int, Field(ge=1, le=100)]


Criteria = Annotated[
    list[Criterion],
    Field(
        max_length=MAX_CRITERIA,
        description="The scoring guide. All marks together must make 100 to approve it",
    ),
]


class RoleplayContent(BaseModel):
    kind: Literal[StepKind.ROLEPLAY]
    situation: LongText = Field(description="Read by the candidate before it starts")
    character_name: ShortText
    character: LongText = Field(
        description="Who the AI plays and how this person behaves. Never shown to the "
        "candidate"
    )
    opening_line: ShortText = Field(description="The first thing the character says")
    goal: ShortText = Field(description="What the candidate should reach")
    criteria: Criteria


class WorkTaskContent(BaseModel):
    kind: Literal[StepKind.WORK_TASK]
    brief: LongText = Field(description="Read by the candidate")
    submit_as: list[SubmitAs] = Field(
        min_length=1, max_length=len(SubmitAs), description="Any one is enough"
    )
    file_types: list[FileType] = Field(
        default=[], max_length=len(FileType), description="Only with `file`"
    )
    criteria: Criteria

    @field_validator("submit_as", "file_types")
    @classmethod
    def _no_repeats[T](cls, values: list[T]) -> list[T]:
        return list(dict.fromkeys(values))


class ExternalContent(BaseModel):
    kind: Literal[StepKind.EXTERNAL]
    instructions: LongText = Field(description="How the team runs the round")
    criteria: Criteria = Field(description="The scorecard the team fills in")


RoundContent = Annotated[
    RoleplayContent | WorkTaskContent | ExternalContent, Field(discriminator="kind")
]


# Requests


class RoundContentUpdate(BaseModel):
    updated_at: LoadedVersion
    content: RoundContent


class InterviewSetupUpdate(InterviewSetup):
    updated_at: LoadedVersion


class VersionRequest(BaseModel):
    updated_at: LoadedVersion


class RoundRequestCreate(BaseModel):
    request: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=2, max_length=REQUEST_MAX_LENGTH
        ),
        BeforeValidator(_remove_null_characters),
    ] = Field(description="The round in HR's own words", examples=["Figma test"])


# Answers


class RoundRead(StepRead):
    content: RoundContent | None = Field(
        description="Only for `roleplay`, `work_task` and `external`, once written"
    )
    test_questions: list[TestQuestionRead] = Field(description="Only for `test`")
    interview_questions: list[InterviewQuestionRead] = Field(
        description="Only for `interview`"
    )
    has_edits: bool = Field(
        description="A person changed its content. Ask before replacing it with new "
        "suggestions"
    )
    problems: list[str] = Field(description="What it needs before it can be approved")
    warnings: list[str] = Field(
        description="Worth a look, such as questions that do not fit the time. They "
        "never block the approval"
    )
    can_run: bool = Field(
        description="False while candidates cannot take this kind of round on Verviq. "
        "It can be finalised, but blocks publishing"
    )
    writing_job: job_schemas.JobRead | None = Field(
        description="The latest request to write the content, or null"
    )


class JobRounds(BaseModel):
    """Everything for the screens of one job, from its rounds to the final review."""

    job_id: str
    rounds: list[RoundRead] = Field(description="In order")
    skills_approved: bool
    rounds_approved: bool = Field(description="The plan, not the content")
    plan_problems: list[str] = Field(description="What the plan needs for approval")
    plan_has_edits: bool = Field(
        description="A person changed a round or its content. Ask before a new plan"
    )
    plan_job: job_schemas.JobRead | None = Field(
        description="The latest request for rounds, or null"
    )
    missing: list[MissingItem] = Field(description="What blocks finalising the job")
    publish_problems: list[str] = Field(
        description="Why the rounds cannot run on Verviq yet. They do not block "
        "finalising"
    )
    finalised_at: datetime | None
    is_locked: bool = Field(
        description="Someone applied or was invited: everything is read only"
    )
    campaign_updated_at: datetime = Field(
        description="Send it back, unchanged, as `updated_at` with the next save"
    )


class JobsQueued(BaseModel):
    items: list[job_schemas.JobQueued]


class RoundOption(BaseModel):
    kind: StepKind
    name: str
    reason: str
    skill_ids: list[str]


class RoundRequestRead(BaseModel):
    job_id: str
    status: JobStatus
    error_code: str
    request: str
    options: list[RoundOption] = Field(
        description="Empty until `done`. The first fits best, and one is always "
        "`external`. Add the chosen one with `PUT /campaigns/{campaign_id}/steps`"
    )


# What the AI returns. OpenAI needs every field to be required. Limits are checked later


class SuggestedRound(BaseModel):
    kind: StepKind
    name: str
    reason: str
    skills: list[str]
    topics: list[str]
    minutes: int
    weight: int
    pass_mark: int


class SuggestedPlan(BaseModel):
    rounds: list[SuggestedRound]


class SuggestedCriterion(BaseModel):
    skill: str
    text: str
    marks: int


class SuggestedRoleplay(BaseModel):
    situation: str
    character_name: str
    character: str
    opening_line: str
    goal: str
    criteria: list[SuggestedCriterion]


class SuggestedWorkTask(BaseModel):
    brief: str
    submit_as: list[SubmitAs]
    file_types: list[FileType]
    criteria: list[SuggestedCriterion]


class SuggestedExternal(BaseModel):
    instructions: str
    criteria: list[SuggestedCriterion]


class SuggestedOption(BaseModel):
    kind: StepKind
    name: str
    reason: str
    skills: list[str]
