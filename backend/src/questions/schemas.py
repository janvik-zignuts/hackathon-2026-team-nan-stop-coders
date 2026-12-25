from datetime import datetime
from typing import Annotated, Any

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
)

from src.campaigns.constants import Proof, SkillNeed
from src.questions.constants import (
    DEFAULT_FOLLOW_UP,
    MAX_ANSWER_SECONDS,
    MAX_EXPECTED_POINTS,
    MAX_HIDDEN_TESTS,
    MAX_OPTIONS,
    MAX_SAMPLE_TESTS,
    MAX_TEST_QUESTIONS,
    MIN_ANSWER_SECONDS,
    CodeLanguage,
    Difficulty,
    InterviewerRole,
    QuestionSource,
    QuestionType,
)
from src.schemas import IdStr


def _remove_null_characters(value: object) -> object:
    # PostgreSQL cannot save them, and text pasted from a PDF can hold some
    return value.replace("\x00", "") if isinstance(value, str) else value


QuestionBody = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=5000),
    BeforeValidator(_remove_null_characters),
]
ShortText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=500),
    BeforeValidator(_remove_null_characters),
]
FollowUp = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=1000),
    BeforeValidator(_remove_null_characters),
]
Marks = Annotated[int, Field(ge=1, le=100)]
Options = Annotated[list[ShortText], Field(max_length=MAX_OPTIONS)]
ExpectedPoints = Annotated[list[ShortText], Field(max_length=MAX_EXPECTED_POINTS)]
# Spaces and line breaks matter in code and its tests, so these are not trimmed
CodeText = Annotated[
    str, StringConstraints(max_length=5000), BeforeValidator(_remove_null_characters)
]
StarterCode = Annotated[
    str, StringConstraints(max_length=10_000), BeforeValidator(_remove_null_characters)
]
QuestionIds = Annotated[list[IdStr], Field(min_length=1, max_length=MAX_TEST_QUESTIONS)]

OPTIONS_HELP = "Only for `choice`: 2 to 6 different options"
CORRECT_HELP = "Only for `choice`: index of the correct option, starting at 0"
POINTS_HELP = "What a good answer covers. Not used for `choice`"
STEP_HELP = "The round it belongs to. It can be left out when the job has one round of this kind"
VERSION_HELP = (
    "The campaign's new `updated_at`. Send this one with the next change of the setup"
)


def reject_null(value: Any) -> Any:
    if value is None:
        raise ValueError("Cannot be null.")
    return value


# Content of a test question


class CodeTest(BaseModel):
    input: CodeText = Field(description="Given to the program on standard input")
    output: CodeText = Field(description="What the program must print")


Starter = Annotated[
    dict[CodeLanguage, StarterCode],
    Field(
        min_length=1,
        description="Code the candidate starts from, for each allowed language",
        examples=[{"python": "def solve():\n    pass"}],
    ),
]


class CodeContent(BaseModel):
    """Code in an online test is not run: AI reads it and suggests the mark."""

    starter: Starter
    sample_tests: list[CodeTest] = Field(
        default=[],
        max_length=MAX_SAMPLE_TESTS,
        description="Examples that the candidate can read. Can be empty",
    )
    hidden_tests: list[CodeTest] = Field(
        default=[],
        max_length=MAX_HIDDEN_TESTS,
        description="Not used any more, so do not ask for them. Older questions can "
        "still have some. Never shown to the candidate",
    )


class TestQuestionContent(BaseModel):
    """Fields that do not belong to the type are ignored."""

    type: QuestionType
    body: QuestionBody
    marks: Marks = Field(description="Weight of this question inside the test")
    options: Options = Field(default=[], description=OPTIONS_HELP)
    correct_option: int | None = Field(default=None, ge=0, description=CORRECT_HELP)
    expected_points: ExpectedPoints = Field(default=[], description=POINTS_HELP)
    code: CodeContent | None = Field(default=None, description="Required for `code`")


class TestQuestionCreate(TestQuestionContent):
    step_id: IdStr | None = Field(default=None, description=STEP_HELP)
    skill_id: IdStr = Field(
        description="A skill of one of the jobs. The question belongs to that job"
    )


class TestQuestionUpdate(BaseModel):
    """Send only what changed. Send `correct_option` whenever `options` is sent."""

    skill_id: IdStr | None = Field(
        default=None, description="A skill of the same job. Cannot be null"
    )
    type: QuestionType | None = Field(default=None, description="Cannot be null")
    body: QuestionBody | None = Field(default=None, description="Cannot be null")
    marks: Marks | None = Field(default=None, description="Cannot be null")
    options: Options | None = Field(default=None, description=OPTIONS_HELP)
    correct_option: int | None = Field(default=None, ge=0, description=CORRECT_HELP)
    expected_points: ExpectedPoints | None = Field(
        default=None, description=POINTS_HELP
    )
    code: CodeContent | None = Field(default=None, description="Required for `code`")

    _not_null = field_validator(
        "skill_id", "type", "body", "marks", "options", "expected_points", mode="before"
    )(reject_null)


class QuestionIdsRequest(BaseModel):
    ids: QuestionIds


class ApproveAllRequest(BaseModel):
    ids: QuestionIds = Field(
        description="The drafts the person has read. Others stay drafts"
    )


class OrderRequest(BaseModel):
    ids: QuestionIds = Field(
        description="Every test question of one round, drafts too, in the new order"
    )


class QuestionContentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    type: QuestionType
    body: str
    marks: int
    options: list[str] = Field(description="Empty unless `choice`")
    correct_option: int | None = Field(description="Index from 0, or null")
    expected_points: list[str]
    code: CodeContent | None = Field(description="Null unless `code`")

    @field_validator("code", mode="before")
    @classmethod
    def _empty_is_none(cls, value: Any) -> Any:
        return value or None


class TestQuestionRead(QuestionContentRead):
    id: str
    step_id: str | None = Field(description="The round it belongs to")
    skill_id: str
    source: QuestionSource = Field(
        description="`ai`: suggested, `person`: written here, `bank`: a saved question"
    )
    approved_at: datetime | None = Field(description="Null while it is a draft")
    position: int


# Interview questions


AnswerSeconds = Annotated[int, Field(ge=MIN_ANSWER_SECONDS, le=MAX_ANSWER_SECONDS)]
ANSWER_SECONDS_HELP = "Voice call: after this time no follow-up is asked. Nobody is cut off. Null: standard"


class InterviewQuestionCreate(BaseModel):
    step_id: IdStr | None = Field(default=None, description=STEP_HELP)
    skill_id: IdStr = Field(
        description="A skill of one of the jobs. The question belongs to that job"
    )
    asked_by: InterviewerRole
    body: QuestionBody
    follow_up: FollowUp = Field(
        default=DEFAULT_FOLLOW_UP, description="Asked at most once after the answer"
    )
    expected_points: ExpectedPoints = Field(
        default=[], description="What a good answer covers"
    )
    difficulty: Difficulty = Difficulty.MEDIUM
    answer_seconds: AnswerSeconds | None = Field(
        default=None, description=ANSWER_SECONDS_HELP
    )


class InterviewQuestionUpdate(BaseModel):
    """Send only what changed. Only `answer_seconds` can be null."""

    skill_id: IdStr | None = None
    asked_by: InterviewerRole | None = None
    body: QuestionBody | None = None
    follow_up: FollowUp | None = None
    expected_points: ExpectedPoints | None = None
    difficulty: Difficulty | None = None
    answer_seconds: AnswerSeconds | None = Field(
        default=None, description=ANSWER_SECONDS_HELP
    )

    _not_null = field_validator(
        "skill_id",
        "asked_by",
        "body",
        "follow_up",
        "expected_points",
        "difficulty",
        mode="before",
    )(reject_null)


class InterviewQuestionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    step_id: str | None = Field(description="The round it belongs to")
    skill_id: str
    asked_by: InterviewerRole
    body: str
    follow_up: str
    expected_points: list[str]
    difficulty: Difficulty
    answer_seconds: int | None = Field(description=ANSWER_SECONDS_HELP)
    source: QuestionSource
    position: int


# Answers of the question APIs


class QuestionsRead(BaseModel):
    job_id: str
    test_questions: list[TestQuestionRead] = Field(description="In order")
    interview_questions: list[InterviewQuestionRead]
    locked: bool = Field(
        description="True when someone has started a step of this job, or the campaign is "
        "closed: read only"
    )
    campaign_updated_at: datetime = Field(description=VERSION_HELP)


class CampaignVersion(BaseModel):
    campaign_updated_at: datetime = Field(description=VERSION_HELP)


class TestQuestionChanged(CampaignVersion):
    question: TestQuestionRead


class TestQuestionsChanged(CampaignVersion):
    test_questions: list[TestQuestionRead] = Field(
        description="Every test question of the job, in order"
    )


class ApprovedQuestions(CampaignVersion):
    approved_ids: list[str] = Field(
        description="Questions approved now. IDs that were no longer drafts are left out"
    )


class InterviewQuestionChanged(CampaignVersion):
    question: InterviewQuestionRead


# Saved questions


class SaveQuestionRequest(BaseModel):
    question_id: IdStr = Field(description="A test question of any campaign")


class FromSavedRequest(BaseModel):
    ids: QuestionIds = Field(description="Saved questions, in the order to add them")
    skill_id: IdStr | None = Field(
        default=None,
        description="Used for questions whose skill name this job does not have",
    )
    step_id: IdStr | None = Field(default=None, description=STEP_HELP)


class SavedQuestionRead(QuestionContentRead):
    id: str
    skill: str = Field(description="Skill name it was saved with")


# What the AI returns for the setup. OpenAI needs every field to be required, and the
# limits are checked afterwards, so that one bad item does not lose the good ones.
# No field may hold a decision about a person


class SuggestedScoreGuide(BaseModel):
    low: str
    middle: str
    high: str


class SuggestedSkill(BaseModel):
    name: str
    need: SkillNeed
    weight: int
    reason: str
    topics: list[str]
    proof: Proof
    score_guide: SuggestedScoreGuide


class SuggestedRules(BaseModel):
    degrees: list[str]
    year_from: int | None
    year_to: int | None
    min_marks: float | None
    min_experience: float | None
    locations: list[str]


class SuggestedSetup(BaseModel):
    skills: list[SuggestedSkill]
    rules: SuggestedRules


class SuggestedStarter(BaseModel):
    language: CodeLanguage
    code: str


class SuggestedCodeTest(BaseModel):
    input: str
    output: str


class SuggestedCode(BaseModel):
    starter: list[SuggestedStarter]
    sample_tests: list[SuggestedCodeTest]


class SuggestedTestQuestion(BaseModel):
    type: QuestionType
    skill: str
    body: str
    marks: int
    options: list[str]
    correct_option: int | None
    expected_points: list[str]
    code: SuggestedCode | None


class SuggestedInterviewQuestion(BaseModel):
    asked_by: InterviewerRole
    skill: str
    body: str
    follow_up: str
    expected_points: list[str]


class SuggestedTest(BaseModel):
    questions: list[SuggestedTestQuestion]


class SuggestedInterview(BaseModel):
    questions: list[SuggestedInterviewQuestion]


class SuggestedQuestions(BaseModel):
    """Only for the prepared suggestions of the demo mode."""

    test_questions: list[SuggestedTestQuestion]
    interview_questions: list[SuggestedInterviewQuestion]
