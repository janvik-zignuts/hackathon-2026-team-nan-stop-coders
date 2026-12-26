from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import (
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationInfo,
    field_validator,
)

from src.background_jobs import schemas as job_schemas
from src.campaigns.constants import (
    DEFAULT_RESUME_PERCENT,
    DESCRIPTION_MAX_LENGTH,
    LAST_SETUP_STEP,
    MAX_FOLLOW_UPS,
    MAX_INTERVIEWERS,
    MAX_MINUTES,
    MAX_RESUME_PERCENT,
    MAX_ROUNDS,
    MAX_SECTION_QUESTIONS,
    MAX_SKILLS,
    MAX_TOPICS,
    MIN_MINUTES,
    MIN_SECTION_MINUTES,
    NAME_MAX_LENGTH,
    ApprovalPart,
    CampaignStatus,
    CampaignTemplate,
    FirstStepAccess,
    InterviewerVoice,
    Monitoring,
    Proof,
    SetupStep,
    SkillNeed,
    StepKind,
    Strictness,
    Tone,
)
from src.candidates.constants import CandidateSource
from src.jobs.constants import MAX_CAMPAIGN_JOBS
from src.jobs.schemas import CampaignJobInput, CampaignJobRead, JobBrief, JobCount
from src.proctoring.schemas import ProctoringSetup
from src.questions.constants import InterviewerRole
from src.rounds.constants import SubmitAs
from src.schemas import IdStr


def _remove_null_characters(value: object) -> object:
    # PostgreSQL cannot save them, and text pasted from a PDF can hold some
    return value.replace("\x00", "") if isinstance(value, str) else value


SkillName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=NAME_MAX_LENGTH),
    BeforeValidator(_remove_null_characters),
]
RuleValue = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=120),
    BeforeValidator(_remove_null_characters),
]
GuideText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=1000),
    BeforeValidator(_remove_null_characters),
]
Topic = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
    BeforeValidator(_remove_null_characters),
]
Topics = Annotated[list[Topic], Field(max_length=MAX_TOPICS)]
Year = Annotated[int, Field(ge=1950, le=2100)]
Percent = Annotated[int, Field(ge=0, le=100)]
LoadedVersion = Annotated[
    AwareDatetime,
    Field(
        description="`setup.updated_at` exactly as received, without shortening it. "
        "409 when someone else saved in the meantime"
    ),
]


# Notices


class NoticeSection(BaseModel):
    heading: str
    items: list[str]


class Notice(BaseModel):
    title: str
    version: int = Field(
        description="A candidate accepts a version. A higher one must be accepted again"
    )
    sections: list[NoticeSection]


class StepNotice(BaseModel):
    step_id: str
    kind: StepKind
    notice: Notice


class CampaignNotice(BaseModel):
    data_notice: Notice = Field(description="Read before applying")
    steps: list[StepNotice] = Field(
        description="Read before each step of this job starts"
    )


# Templates and list


class TemplateStep(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    kind: StepKind
    minutes: int
    weight: int = Field(description="Share of the overall score in percent")
    pass_mark: int


class TemplateRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: CampaignTemplate
    title: str
    notes: str
    steps: list[TemplateStep]


class TemplateList(BaseModel):
    items: list[TemplateRead]


class CampaignListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str = Field(description="Can be empty while a draft")
    template: CampaignTemplate
    jobs: list[JobBrief] = Field(description="In order, also inactive ones")
    openings: int = Field(description="All active jobs together")
    opens_on: date | None = Field(description="In the organisation's timezone")
    closes_on: date | None = Field(description="In the organisation's timezone")
    status: CampaignStatus
    setup_step: int = Field(description="Setup screen a draft reopens at, 0 to 4")
    candidate_count: int = Field(
        description="Applications, without those whose data was deleted. Someone who "
        "applied for two jobs counts twice"
    )
    created_at: datetime


# One campaign


class SectionLead(BaseModel):
    """One interviewer, and the part of the interview this one leads."""

    role: InterviewerRole = Field(description="Each role can be used once")
    section: RuleValue = Field(description="Name of the part", examples=["Job skills"])
    focus: Annotated[
        str,
        StringConstraints(strip_whitespace=True, max_length=300),
        BeforeValidator(_remove_null_characters),
    ] = Field(default="", description="What to concentrate on. Can be empty")
    minutes: Annotated[int, Field(ge=MIN_SECTION_MINUTES, le=90)] | None = Field(
        default=None,
        description="Time of this part. Null: a share of the round by its questions",
    )
    weight: Percent | None = Field(
        default=None,
        description="Share of the interview score in percent. Set it for every part, "
        "together 100, or for none. None: the weights of the skills decide",
    )
    max_questions: Annotated[int, Field(ge=1, le=MAX_SECTION_QUESTIONS)] | None = Field(
        default=None,
        description="Most main questions in this part of a voice interview. In a "
        "written one it only limits those about the resume. Null: no limit",
    )
    max_follow_ups: Annotated[int, Field(ge=0, le=MAX_FOLLOW_UPS)] = Field(
        default=MAX_FOLLOW_UPS, description="After each answer: 0 or 1"
    )
    name: Annotated[
        str,
        StringConstraints(strip_whitespace=True, max_length=60),
        BeforeValidator(_remove_null_characters),
    ] = Field(default="", description="What the interviewer is called. Empty: standard")
    voice: InterviewerVoice | None = Field(
        default=None, description="Null: the standard voice of the role"
    )
    tone: Tone | None = Field(
        default=None, description="Null: friendly for HR, neutral for the others"
    )
    strictness: Strictness = Field(
        default=Strictness.MEDIUM,
        description="How much the interviewer asks for detail",
    )
    extra_question_skill: Annotated[
        str,
        StringConstraints(strip_whitespace=True, max_length=NAME_MAX_LENGTH),
        BeforeValidator(_remove_null_characters),
    ] = Field(
        default="",
        description="Name of a skill of this job. In a voice call AI makes up one more "
        "question about it when time is left. Empty: no extra question",
    )


class InterviewSetup(BaseModel):
    """Who asks what in an AI interview."""

    interviewers: Annotated[
        list[SectionLead], Field(min_length=1, max_length=MAX_INTERVIEWERS)
    ] = Field(description="1 to 5, in the order they speak")
    resume_percent: Annotated[int, Field(ge=0, le=MAX_RESUME_PERCENT)] = Field(
        description="Written interview: share of questions about the candidate's own "
        "resume. Voice interview: AI writes every question; 0 means that it does not "
        "use the resume"
    )
    proctoring: ProctoringSetup | None = Field(
        default=None,
        description="Camera checks. `is_enabled` is only how the box on an invitation "
        "starts; the invitation decides. Null: off",
    )

    @field_validator("interviewers")
    @classmethod
    def _each_role_once(cls, value: list[SectionLead]) -> list[SectionLead]:
        if len({lead.role for lead in value}) != len(value):
            raise ValueError("Use each kind of interviewer only once.")
        weights = [lead.weight for lead in value if lead.weight is not None]
        if weights and len(weights) != len(value):
            raise ValueError("Set a weight for every section, or for none.")
        if weights and sum(weights) != 100:
            raise ValueError("The weights of all sections must add up to 100.")
        return value


STANDARD_INTERVIEWERS = [
    SectionLead(role=InterviewerRole.HR, section="Introduction"),
    SectionLead(role=InterviewerRole.DOMAIN, section="Job knowledge"),
    SectionLead(role=InterviewerRole.MANAGER, section="Working style"),
]
NEW_INTERVIEW_SETUP = InterviewSetup(
    interviewers=STANDARD_INTERVIEWERS, resume_percent=DEFAULT_RESUME_PERCENT
)
# Rounds from before this choice existed. They never had questions about the resume
OLD_INTERVIEW_SETUP = InterviewSetup(
    interviewers=STANDARD_INTERVIEWERS, resume_percent=0
)


class StepRead(BaseModel):
    """One round of a job."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    kind: StepKind
    name: str
    reason: str = Field(description="Why AI suggested it. Empty when a person added it")
    skill_ids: list[str] = Field(description="Skills of this job that it checks")
    topics: list[str]
    submit_as: list[SubmitAs] = Field(
        description="Only for `work_task`: how the candidate hands it in. Empty for "
        "other kinds, and while nothing is chosen: AI then chooses when it writes the "
        "content"
    )
    approved_at: datetime | None = Field(
        description="When a person approved its content, or null"
    )
    position: int = Field(description="0 for the first round")
    minutes: int
    weight: int = Field(description="Share of the overall score in percent")
    pass_mark: int = Field(description="Only adds a label. It never moves anyone")
    monitoring: Monitoring
    interview_setup: InterviewSetup | None = Field(
        description="Only for `interview`: the interviewers and the mix of questions"
    )

    @field_validator("interview_setup", mode="before")
    @classmethod
    def _empty_is_standard(cls, value: object, info: ValidationInfo) -> object:
        if value:
            return value
        is_interview = info.data.get("kind") == StepKind.INTERVIEW
        return OLD_INTERVIEW_SETUP if is_interview else None

    notice_version: int = Field(description="Goes up when monitoring changes")


class ScoreGuide(BaseModel):
    """What each score means."""

    low: GuideText = ""
    middle: GuideText = ""
    high: GuideText = ""


class SkillRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    need: SkillNeed
    weight: int = Field(description="Share in percent. All skills together make 100")
    reason: str = Field(description="Why AI suggested it. Empty when a person added it")
    topics: list[str] = Field(description="What the skill covers")
    proof: Proof | None = Field(
        description="How to prove it, which decides the kind of round. `know`: test, "
        "`explain`: interview, `make`: work_task. Null when nobody chose"
    )
    score_guide: ScoreGuide
    position: int


class RuleRead(BaseModel):
    """Null and empty lists do not matter."""

    model_config = ConfigDict(from_attributes=True)

    degrees: list[str] = []
    year_from: int | None = None
    year_to: int | None = None
    min_marks: float | None = None
    min_experience: float | None = None
    locations: list[str] = []


class PersonRead(BaseModel):
    id: str = Field(description="User ID")
    name: str


class ApprovalRead(BaseModel):
    part: ApprovalPart
    approved_by: PersonRead
    approved_at: datetime


class JobSetup(BaseModel):
    """The setup of one job. Its steps are in `jobs[].steps`."""

    job_id: str
    skills: list[SkillRead]
    approvals: list[ApprovalRead] = Field(
        description="`skills` and `steps` of this job, only when approved"
    )
    is_locked: bool = Field(
        description="Someone applied or was invited: the job details, skills, rounds, "
        "interviewers and questions are read only. Add a new job to hire with another setup"
    )
    suggestions_simulated: bool = Field(
        description="The last suggestions came from a prepared template, not from AI"
    )
    suggestion_job: job_schemas.JobRead | None = Field(
        description="The latest request for skills for this job, or null"
    )
    finalised_at: datetime | None = Field(
        description="A person confirmed the whole setup. It is read only until reopened"
    )
    can_update_from_opening: bool = Field(
        description="Only in a draft: the setup of the job itself is newer. Offer "
        "`POST /campaigns/{campaign_id}/jobs/{job_id}/sync`"
    )


class CampaignSetup(BaseModel):
    """Everything for the setup and settings screens."""

    setup_step: int = Field(description="Setup screen to reopen, 0 to 4")
    first_step_access: FirstStepAccess = Field(
        description="`open`: start at once. `approval`: wait for a person"
    )
    jobs: list[JobSetup] = Field(description="In the order of `jobs`")
    rules: RuleRead = Field(description="Who can apply, the same for every job")
    rules_approval: ApprovalRead | None = Field(
        description="Null while who can apply still needs approval"
    )
    monitoring: Monitoring | None = Field(
        description="The choice for every step. Null when there is no step"
    )
    reviewers: list[PersonRead] = Field(description="Teammates who rate candidates")
    public_slug: str | None = Field(description="Null until published")
    public_url: str | None = Field(description="Apply page to share. Null until then")
    published_at: datetime | None
    closed_at: datetime | None
    has_applications: bool = Field(
        description="Someone applied: a published campaign keeps its name"
    )
    updated_at: datetime = Field(
        description="Send it back, unchanged, with the next save"
    )


class CampaignJobDetail(CampaignJobRead):
    steps: list[StepRead] = Field(description="What people do for this job, in order")


class CampaignRead(BaseModel):
    id: str
    name: str
    template: CampaignTemplate
    description: str = Field(description="Plain text. Never show it as HTML")
    jobs: list[CampaignJobDetail] = Field(description="In order, also inactive ones")
    openings: int = Field(description="All active jobs together")
    opens_on: date | None
    closes_on: date | None
    registration_enabled: bool = Field(
        description="False: the public link takes nobody new"
    )
    status: CampaignStatus
    created_at: datetime
    rules_in_words: list[str] = Field(
        description="Who can apply, one line for each rule. Empty when nothing matters"
    )
    setup: CampaignSetup | None = Field(
        description="Null for people without `campaigns.update`"
    )


# Requests


class CampaignCreate(BaseModel):
    """Nothing to send: a campaign always starts blank. Older fields are ignored."""


class JobPick(BaseModel):
    job_id: IdStr = Field(description="A job with `is_ready` true, from `GET /jobs`")
    updated_at: LoadedVersion


class JobSync(BaseModel):
    updated_at: LoadedVersion


class JobAdded(BaseModel):
    job_id: str
    campaign: CampaignRead


class CampaignUpdate(BaseModel):
    """Send only what changed. A draft accepts incomplete values."""

    updated_at: LoadedVersion
    name: (
        Annotated[
            str,
            StringConstraints(strip_whitespace=True, max_length=NAME_MAX_LENGTH),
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
    ) = Field(default=None, description="About the campaign, for the apply page")
    jobs: (
        Annotated[list[CampaignJobInput], Field(max_length=MAX_CAMPAIGN_JOBS)] | None
    ) = Field(
        default=None,
        description="The jobs of this campaign that stay, in this order. A job that is "
        "left out leaves the campaign with its setup, which is refused when someone "
        "applied for it here. Add one with `POST .../jobs/from-opening`",
    )
    registration_enabled: bool | None = None
    opens_on: date | None = Field(default=None, description="Null only in a draft")
    closes_on: date | None = Field(default=None, description="Null only in a draft")
    setup_step: Annotated[int, Field(ge=0, le=LAST_SETUP_STEP)] | None = Field(
        default=None, description="Can be saved in every status"
    )
    first_step_access: FirstStepAccess | None = None

    @field_validator(
        "name",
        "description",
        "jobs",
        "registration_enabled",
        "setup_step",
        "first_step_access",
        mode="before",
    )
    @classmethod
    def _not_null(cls, value: object) -> object:
        if value is None:
            raise ValueError("Must not be null.")
        return value


class SkillInput(BaseModel):
    id: IdStr | None = Field(default=None, description="Left out for a new skill")
    name: SkillName
    need: SkillNeed
    weight: Percent
    topics: Topics | None = Field(
        default=None, description="Left out or null keeps the saved list"
    )
    proof: Proof | None = Field(
        default=None, description="Left out or null keeps the saved choice"
    )
    score_guide: ScoreGuide | None = Field(
        default=None, description="Left out or null keeps the saved text"
    )


class SkillsUpdate(BaseModel):
    updated_at: LoadedVersion
    skills: list[SkillInput] = Field(
        max_length=MAX_SKILLS,
        description="The full list in order. A saved skill that is not in it is "
        "removed, together with its questions",
    )


class RulesUpdate(BaseModel):
    """The full set of rules. Left out, null and empty do not matter."""

    updated_at: LoadedVersion
    degrees: list[RuleValue] = Field(default=[], max_length=30)
    year_from: Year | None = None
    year_to: Year | None = None
    min_marks: (
        Annotated[Decimal, Field(ge=0, le=100, max_digits=5, decimal_places=2)] | None
    ) = None
    min_experience: (
        Annotated[Decimal, Field(ge=0, le=60, max_digits=3, decimal_places=1)] | None
    ) = None
    locations: list[RuleValue] = Field(default=[], max_length=30)

    @field_validator("degrees", "locations")
    @classmethod
    def _no_repeats(cls, values: list[str]) -> list[str]:
        unique: dict[str, str] = {}
        for value in values:
            unique.setdefault(value.lower(), value)
        return list(unique.values())

    @field_validator("year_to")
    @classmethod
    def _year_order(cls, value: int | None, info: ValidationInfo) -> int | None:
        year_from = info.data.get("year_from")
        if value is not None and year_from is not None and value < year_from:
            raise ValueError("Must be the same as the first year, or later.")
        return value


class StepInput(BaseModel):
    """One round. A field that is left out keeps its saved value."""

    id: IdStr | None = Field(default=None, description="Left out for a new round")
    kind: StepKind = Field(
        description="Changing the kind of a saved round removes its content"
    )
    name: SkillName | None = Field(
        default=None, description="A new round without a name gets the name of its kind"
    )
    skill_ids: Annotated[list[IdStr], Field(max_length=MAX_SKILLS)] | None = Field(
        default=None,
        description="Skills of this job that the round checks. Optional. Empty: all "
        "skills of the job",
    )
    topics: Topics | None = None
    submit_as: Annotated[list[SubmitAs], Field(max_length=len(SubmitAs))] | None = (
        Field(
            default=None,
            description="Only for `work_task`: only `code`, only `project`, or any of "
            "`text`, `file` and `link` together. Empty: AI chooses when it writes the "
            "content. Changing it on a saved round removes its content, so ask first",
        )
    )
    minutes: Annotated[int, Field(ge=MIN_MINUTES, le=MAX_MINUTES)]
    weight: Percent = Field(description="With one round this is always saved as 100")
    pass_mark: Percent


class StepsUpdate(BaseModel):
    updated_at: LoadedVersion
    steps: list[StepInput] = Field(
        min_length=1,
        max_length=MAX_ROUNDS,
        description="The full list, in the order candidates take them. A saved round "
        "that is not in it is removed, together with its content",
    )


class ApprovalCreate(BaseModel):
    updated_at: AwareDatetime | None = Field(
        default=None,
        description="`setup.updated_at` as received, so that nobody approves a change "
        "they have not seen. Without it the saved version is approved",
    )


class MonitoringUpdate(BaseModel):
    monitoring: Monitoring


class ReviewersUpdate(BaseModel):
    user_ids: list[IdStr] = Field(
        max_length=200, description="The full list. An empty list removes everyone"
    )


class StatusUpdate(BaseModel):
    status: CampaignStatus = Field(
        description="`paused`, `published` (resume) or `closed`. A closed campaign "
        "cannot open again"
    )


# Other answers


class ReviewerOption(BaseModel):
    id: str = Field(description="User ID, for `user_ids`")
    name: str
    roles: list[str] = Field(description="Names of the person's roles")


class ReviewerOptions(BaseModel):
    items: list[ReviewerOption]


class MissingItem(BaseModel):
    step: SetupStep = Field(description="Setup screen that fixes it")
    job_id: str | None = Field(description="The job it is about, or null")
    text: str


class MissingItems(BaseModel):
    missing: list[MissingItem] = Field(description="Empty when it can be published")


class QrCode(BaseModel):
    svg: str = Field(description="An `<svg>` element without a fixed size")


class StageCounts(BaseModel):
    applied: int = 0
    test: int = 0
    interview: int = 0
    work_task: int = 0
    group_discussion: int = 0
    selected: int = 0
    rejected: int = 0


class CampaignProgress(BaseModel):
    """People whose data was deleted are not counted."""

    applied: int = Field(
        description="All applications. Someone who applied for two jobs counts twice"
    )
    tested: int | None = Field(
        description="People who finished an online test, whatever happened later. "
        "Null when no job has a test"
    )
    interviewed: int | None = Field(
        description="People who finished an AI interview, whatever happened later. "
        "Null when no job has an interview"
    )
    selected: int
    on_hold: int = Field(description="People on hold who are not decided yet")
    stages: StageCounts = Field(description="Where people are now")
    sources: dict[CandidateSource, int] = Field(
        description="Where people come from. Every source is there, also with 0"
    )
    jobs: list[JobCount] = Field(description="In order, also inactive ones")
