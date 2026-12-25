from datetime import datetime
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from src.campaigns.constants import (
    MAX_EXTERNAL_MINUTES,
    MAX_ROUNDS,
    MAX_SKILLS,
    MIN_MINUTES,
    Proof,
    SkillNeed,
    StepKind,
)
from src.campaigns.schemas import (
    CampaignRead,
    InterviewSetup,
    LoadedVersion,
    Percent,
    ScoreGuide,
    SkillName,
    Topics,
)
from src.jobs.constants import (
    DEPARTMENT_MAX_LENGTH,
    DESCRIPTION_MAX_LENGTH,
    MAX_EXPERIENCE,
    TITLE_MAX_LENGTH,
    EmploymentType,
)
from src.jobs.schemas import Industry, Requirements
from src.pagination import PaginatedData
from src.questions.constants import (
    DEFAULT_FOLLOW_UP,
    Difficulty,
    InterviewerRole,
    QuestionSource,
)
from src.questions.schemas import (
    AnswerSeconds,
    ExpectedPoints,
    FollowUp,
    QuestionBody,
    TestQuestionContent,
)
from src.rounds.schemas import RoundContent
from src.schemas import IdStr
from src.templates.constants import NAME_MAX_LENGTH, ReadyMadeCode

# The setup of a job without its IDs. Saved templates are checked with it when they load

Name = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=NAME_MAX_LENGTH),
]


class TemplateJob(BaseModel):
    title: Annotated[str, StringConstraints(max_length=TITLE_MAX_LENGTH)] = ""
    description: Annotated[
        str, StringConstraints(max_length=DESCRIPTION_MAX_LENGTH)
    ] = ""
    industry: Industry = ""
    requirements: Requirements = []
    department: Annotated[str, StringConstraints(max_length=DEPARTMENT_MAX_LENGTH)] = ""
    employment_type: EmploymentType | None = None
    experience_min: float | None = Field(default=None, ge=0, le=MAX_EXPERIENCE)
    experience_max: float | None = Field(default=None, ge=0, le=MAX_EXPERIENCE)


class TemplateSkill(BaseModel):
    id: IdStr = Field(description="Only connects the parts of this template")
    name: SkillName
    need: SkillNeed
    weight: Percent
    reason: str = ""
    topics: Topics = []
    proof: Proof | None = None
    score_guide: ScoreGuide = ScoreGuide()


class TemplateTestQuestion(TestQuestionContent):
    skill_id: IdStr
    source: QuestionSource


class TemplateInterviewQuestion(BaseModel):
    skill_id: IdStr
    asked_by: InterviewerRole
    body: QuestionBody
    follow_up: FollowUp = DEFAULT_FOLLOW_UP
    expected_points: ExpectedPoints = []
    difficulty: Difficulty = Difficulty.MEDIUM
    answer_seconds: AnswerSeconds | None = None
    source: QuestionSource


class TemplateRound(BaseModel):
    kind: StepKind
    name: Annotated[str, StringConstraints(max_length=120)]
    reason: str = ""
    skill_ids: list[IdStr]
    topics: Topics = []
    minutes: Annotated[int, Field(ge=MIN_MINUTES, le=MAX_EXTERNAL_MINUTES)]
    weight: Percent
    pass_mark: Percent
    interview_setup: InterviewSetup | None = Field(
        default=None, description="Only for `interview`"
    )
    content: RoundContent | None = Field(
        default=None, description="Only for `roleplay`, `work_task` and `external`"
    )
    test_questions: list[TemplateTestQuestion] = []
    interview_questions: list[TemplateInterviewQuestion] = []


class TemplateSetup(BaseModel):
    """Everything a new job starts with. Version 1."""

    job: TemplateJob
    skills: Annotated[list[TemplateSkill], Field(max_length=MAX_SKILLS)]
    rounds: Annotated[list[TemplateRound], Field(max_length=MAX_ROUNDS)]

    @model_validator(mode="after")
    def _check_skill_ids(self) -> Self:
        known = {skill.id for skill in self.skills}
        if len(known) != len(self.skills):
            raise ValueError("Two skills have the same ID.")
        used: set[str] = set()
        for row in self.rounds:
            used.update(row.skill_ids)
            used.update(question.skill_id for question in row.test_questions)
            used.update(question.skill_id for question in row.interview_questions)
            if row.content is not None:
                used.update(line.skill_id for line in row.content.criteria)
        if used - known:
            raise ValueError("A round uses a skill that is not in the list.")
        return self


# Requests


class TemplateCreate(BaseModel):
    name: Name
    campaign_id: IdStr
    job_id: IdStr = Field(description="Every part of this job must be approved")


class TemplateUpdate(BaseModel):
    name: Name


class JobFromTemplate(BaseModel):
    template_id: ReadyMadeCode | IdStr = Field(
        description="`id` of a saved template, or `campus`, `lateral` or `sales`"
    )
    title: (
        Annotated[
            str,
            StringConstraints(
                strip_whitespace=True, min_length=1, max_length=TITLE_MAX_LENGTH
            ),
        ]
        | None
    ) = Field(default=None, description="Leave it out to use the title it has")
    updated_at: LoadedVersion


class JobDuplicate(BaseModel):
    updated_at: LoadedVersion


# Answers


class RoundBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    kind: StepKind
    name: str
    minutes: int
    weight: int


class TemplateItem(BaseModel):
    id: str = Field(description="Send it as `template_id`")
    name: str
    notes: str = Field(description="Only for ready-made ones, or empty")
    is_ready_made: bool = Field(description="By Verviq: cannot be renamed or deleted")
    job_title: str
    skills: list[str] = Field(description="Names, in order")
    rounds: list[RoundBrief]
    created_by: str | None = Field(description="Name, or null for ready-made ones")
    created_at: datetime | None = Field(description="Null for ready-made ones")


class TemplateRead(TemplateItem):
    setup: TemplateSetup = Field(description="Includes the answers of the questions")


class TemplateLibrary(PaginatedData[TemplateItem]):
    ready_made: list[TemplateItem] = Field(
        description="Always the same three, on every page. Not counted in `total`"
    )


class JobAdded(BaseModel):
    job_id: str = Field(description="The new job. Open its setup")
    campaign: CampaignRead
