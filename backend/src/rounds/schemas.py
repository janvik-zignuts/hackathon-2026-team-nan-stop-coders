from datetime import datetime
from typing import Annotated, Any, Literal, Self

from pydantic import (
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from src.background_jobs import schemas as job_schemas
from src.background_jobs.constants import JobStatus
from src.campaigns.constants import StepKind
from src.campaigns.schemas import InterviewSetup, MissingItem, StepRead
from src.group_discussions.constants import MAX_BRIEF_LENGTH, TopicSource
from src.group_discussions.constants import MAX_TOPIC_LENGTH as MAX_DISCUSSION_TOPIC
from src.group_discussions.schemas import DiscussionSetup
from src.projects.schemas import ProjectContent, SuggestedProject
from src.questions.constants import (
    MAX_HIDDEN_TESTS,
    MAX_SAMPLE_TESTS,
    CodeLanguage,
)
from src.questions.schemas import (
    CodeTest,
    InterviewQuestionRead,
    Starter,
    StarterCode,
    SuggestedCodeTest,
    SuggestedStarter,
    TestQuestionRead,
)
from src.rounds.constants import (
    MAX_ATTACHMENTS,
    MAX_CODE_PROBLEMS,
    MAX_CRITERIA,
    REQUEST_MAX_LENGTH,
    FileType,
    SubmitAs,
)
from src.schemas import IdStr
from voice_agent.contract import TopicCategory

SET_BY_SERVER = "Set by the server. What you send is ignored"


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
    by_tests: bool = Field(
        default=False,
        description="Only with hidden tests, in `code_tasks` or `project`: they give the "
        "mark of this line. AI suggests the others",
    )
    problem: Annotated[int, Field(ge=1, le=MAX_CODE_PROBLEMS)] | None = Field(
        default=None,
        description="Only with `by_tests`: the number of a problem in `code_tasks`, from "
        "1. Null: the hidden tests of all problems together",
    )

    @model_validator(mode="after")
    def _problem_needs_tests(self) -> Self:
        if not self.by_tests:
            self.problem = None
        return self


Criteria = Annotated[
    list[Criterion],
    Field(
        max_length=MAX_CRITERIA,
        description="The scoring guide. All marks together must make 100 to approve it",
    ),
]


class Attachment(BaseModel):
    """A file that HR gives to the candidates."""

    id: IdStr = Field(description="From `POST /files` with the kind `task_file`")
    filename: str = Field(default="", description=SET_BY_SERVER)
    mime_type: str = Field(default="", description=SET_BY_SERVER)
    size: int = Field(default=0, description=f"In bytes. {SET_BY_SERVER}")


class CodeSolution(BaseModel):
    """A right answer, only to check the tests. Never shown to a candidate."""

    language: CodeLanguage
    code: StarterCode


class CodeProblem(BaseModel):
    """One program that reads standard input and prints its answer."""

    title: Annotated[
        str,
        StringConstraints(strip_whitespace=True, max_length=200),
        BeforeValidator(_remove_null_characters),
    ] = Field(default="", description="Short name, read by the candidate")
    description: Annotated[
        str,
        StringConstraints(strip_whitespace=True, max_length=5000),
        BeforeValidator(_remove_null_characters),
    ] = Field(
        default="",
        description="What to write. It can be empty when there is one problem and `brief` "
        "says it",
    )
    starter: Starter
    sample_tests: list[CodeTest] = Field(
        default=[],
        max_length=MAX_SAMPLE_TESTS,
        description="Examples that the candidate sees and can run",
    )
    hidden_tests: list[CodeTest] = Field(
        default=[],
        max_length=MAX_HIDDEN_TESTS,
        description="Run after submitting. They mark the lines of the scoring guide with "
        "`by_tests`. Never shown to the candidate",
    )
    solution: CodeSolution | None = Field(
        default=None,
        description="A right answer. The server runs every test with it, to find wrong "
        "tests. Left out: the saved one stays. Never shown to the candidate",
    )
    test_count: int | None = Field(
        default=None,
        description="Set by the server: how many tests the solution passed, samples and "
        "hidden ones. Null: not checked, or the check failed. What you send is ignored",
    )
    check_problems: list[str] = Field(
        default=[],
        description="Set by the server: what the last check found. The round cannot be "
        "approved while there is any. What you send is ignored",
    )


class WorkTaskContent(BaseModel):
    kind: Literal[StepKind.WORK_TASK]
    brief: LongText = Field(description="Read by the candidate")
    attachments: Annotated[list[Attachment], Field(max_length=MAX_ATTACHMENTS)] = Field(
        default=[],
        description="Files for the candidate, such as a logo or a list. New content by "
        "AI keeps them",
    )
    submit_as: list[SubmitAs] = Field(
        min_length=1, max_length=len(SubmitAs), description="Any one is enough"
    )
    file_types: list[FileType] = Field(
        default=[], max_length=len(FileType), description="Only with `file`"
    )
    code_tasks: list[CodeProblem] = Field(
        default=[],
        max_length=MAX_CODE_PROBLEMS,
        description="Only with `code`, and optional: 1 to 3 problems with starter code, "
        "examples and hidden tests. Empty: the candidate chooses the language and runs "
        "own input, and AI suggests every mark",
    )
    project: ProjectContent | None = Field(
        default=None,
        description="Only with `project`. Choose from `GET /project-kits`",
    )
    kind_note: str = Field(
        default="",
        description="One sentence from AI when the chosen `submit_as` does not fit the "
        f"job well, else empty. Show it to HR. {SET_BY_SERVER}",
    )
    criteria: Criteria

    @model_validator(mode="before")
    @classmethod
    def _read_older_content(cls, values: Any) -> Any:
        """Content from when a task could have only one problem."""
        if not isinstance(values, dict) or "code_task" not in values:
            return values
        values = dict(values)
        old = values.pop("code_task")
        if old and not values.get("code_tasks"):
            values["code_tasks"] = [old]
        return values

    @field_validator("submit_as", "file_types")
    @classmethod
    def _no_repeats[T](cls, values: list[T]) -> list[T]:
        return list(dict.fromkeys(values))


class DiscussionContent(DiscussionSetup):
    """What one candidate discusses with AI people. `minutes` of the round is its length."""

    kind: Literal[StepKind.GROUP_DISCUSSION]

    @model_validator(mode="before")
    @classmethod
    def _read_older_rows(cls, value: object) -> object:
        """Before December 26, 2026 it was written for a group of candidates."""
        if not isinstance(value, dict) or "background" not in value:
            return value
        return {
            "kind": value.get("kind"),
            "topic_source": TopicSource.FIXED,
            "topic": str(value.get("topic") or "")[:MAX_DISCUSSION_TOPIC].strip(),
            "brief": str(value["background"] or "")[:MAX_BRIEF_LENGTH].strip(),
        }


# The content of every kind that has no questions
RoundContent = Annotated[
    WorkTaskContent | DiscussionContent, Field(discriminator="kind")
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
        description="Only for a round without questions, once written"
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
    checking_job: job_schemas.JobRead | None = Field(
        description="The latest check of the hidden tests of a project, or null"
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
        description="Empty until `done`, then the kind of round that fits best. Its "
        "`reason` says what it cannot cover. Add it with `PUT "
        "/campaigns/{campaign_id}/steps`"
    )


# What the AI returns. OpenAI needs every field to be required. Limits are checked later


class SuggestedRound(BaseModel):
    kind: StepKind
    name: str
    reason: str
    skills: list[str]
    topics: list[str]
    submit_as: list[SubmitAs]
    minutes: int
    weight: int
    pass_mark: int


class SuggestedPlan(BaseModel):
    rounds: list[SuggestedRound]


class SuggestedCriterion(BaseModel):
    skill: str
    text: str
    marks: int
    by_tests: bool
    problem: int | None


class SuggestedCodeProblem(BaseModel):
    title: str
    description: str
    starter: list[SuggestedStarter]
    sample_tests: list[SuggestedCodeTest]
    hidden_tests: list[SuggestedCodeTest]
    solution: SuggestedStarter


class SuggestedWorkTask(BaseModel):
    brief: str
    submit_as: list[SubmitAs]
    kind_note: str
    file_types: list[FileType]
    code_tasks: list[SuggestedCodeProblem]
    project: SuggestedProject | None
    criteria: list[SuggestedCriterion]


class SuggestedDiscussion(BaseModel):
    topic: str
    brief: str
    category: TopicCategory


class SuggestedOption(BaseModel):
    kind: StepKind
    name: str
    reason: str
    skills: list[str]
