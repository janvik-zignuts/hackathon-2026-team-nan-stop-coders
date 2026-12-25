from datetime import datetime
from typing import Annotated, Any

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Discriminator,
    Field,
    RootModel,
    StrictInt,
    Tag,
)

from src.attempts.constants import (
    MAX_CODE_LENGTH,
    MAX_EXPLANATION_LENGTH,
    MAX_TEXT_LENGTH,
    MAX_WARNINGS_PER_ATTEMPT,
    MAX_WARNINGS_PER_REQUEST,
    AttemptMode,
    AttemptState,
    WarningType,
)
from src.campaigns.constants import Monitoring, StepKind
from src.campaigns.schemas import Notice
from src.questions.constants import CodeLanguage, QuestionType
from src.schemas import IdStr


def _remove_null_characters(value: str) -> str:
    # PostgreSQL cannot store them
    return value.replace("\x00", "")


SafeText = Annotated[str, AfterValidator(_remove_null_characters)]

# Notice


class StepNotice(BaseModel):
    step_id: str
    kind: StepKind
    version: int = Field(description="Send it back when accepting")
    monitoring: Monitoring = Field(
        description="What is checked for this person. `screen` when camera checks were "
        "switched off for them"
    )
    notice: Notice = Field(description="Title and lists to show, as plain text")
    accepted: bool = Field(description="True when this version is already accepted")


class NoticeAccept(BaseModel):
    version: int = Field(ge=1, description="The `version` of the notice that was read")


# Attempt


class AttemptStart(BaseModel):
    mode: AttemptMode = Field(
        default=AttemptMode.TEXT,
        description="Only for the interview. The rest, and a person with approved text "
        "only, always get `text`",
    )


class AttemptSummary(BaseModel):
    id: str
    step_id: str
    kind: StepKind
    number: int = Field(description="1 for the first try, 2 for a second try")
    state: AttemptState = Field(
        description="`dropped`: the interview is paused until the next contact. "
        "`needs_team`: a person decides what happens"
    )
    mode: AttemptMode
    monitoring: Monitoring = Field(description="Which warning types can be sent")
    started_at: datetime
    deadline_at: datetime = Field(description="End of the time, on the server's clock")
    server_now: datetime = Field(
        description="Use the difference with the computer's clock for the countdown and "
        "for `happened_at` of warnings"
    )
    submitted_at: datetime | None


class SampleTest(BaseModel):
    input: str
    output: str


class CandidateQuestion(BaseModel):
    """A test question without its key, expected points or hidden tests."""

    id: str
    type: QuestionType
    body: str = Field(description="Plain text")
    marks: int = Field(description="Weight inside the test")
    options: list[str] = Field(
        description="Only for `choice`, otherwise empty. In this person's own order"
    )
    starter: dict[str, str] = Field(
        description="Only for `code`: the first code for each language"
    )
    sample_tests: list[SampleTest] = Field(description="Only for `code`")


class SavedAnswer(BaseModel):
    question_id: str
    value: dict[str, Any] = Field(
        description='`{"option": 1}`, `{"text": ""}` or `{"language": "", "code": ""}`'
    )
    saved_at: datetime


class AttemptRead(AttemptSummary):
    questions: list[CandidateQuestion] = Field(
        description="In this person's own order, the same after a reload. Only for a test that is still running. Every other "
        "kind has its own API: `GET /candidate/attempts/{attempt_id}` with `/interview` "
        "or `/work-task`"
    )
    answers: list[SavedAnswer] = Field(
        description="Saved answers of a test that is still running"
    )


# Answers


class ChoiceAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    option: Annotated[StrictInt, Field(ge=0)] | None = Field(
        description="Index in the `options` this person got, from 0. `null` clears the "
        "answer"
    )


class TextAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: SafeText = Field(max_length=MAX_TEXT_LENGTH)


class CodeAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    language: CodeLanguage
    code: SafeText = Field(max_length=MAX_CODE_LENGTH)


def _get_answer_kind(value: Any) -> str:
    if isinstance(value, ChoiceAnswer | TextAnswer | CodeAnswer):
        fields = set(type(value).model_fields)
    else:
        fields = set(value) if isinstance(value, dict) else set()
    if "option" in fields:
        return "choice"
    if fields & {"code", "language"}:
        return "code"
    return "text"


class AnswerSave(
    RootModel[
        Annotated[
            Annotated[ChoiceAnswer, Tag("choice")]
            | Annotated[TextAnswer, Tag("text")]
            | Annotated[CodeAnswer, Tag("code")],
            Discriminator(_get_answer_kind),
        ]
    ]
):
    """The answer in the shape of the question's type.

    `choice`: `{"option": 1}`. `written` and `case`: `{"text": "..."}`.
    `code`: `{"language": "python", "code": "..."}`.
    """


class AnswerSaved(BaseModel):
    question_id: str
    saved_at: datetime


# Warnings


class WarningCreate(BaseModel):
    client_id: SafeText = Field(
        min_length=1,
        max_length=64,
        description="Created in the browser. The same ID is saved only once",
    )
    type: WarningType
    happened_at: AwareDatetime = Field(
        description="With a timezone. Moved into the attempt's time when outside it"
    )
    seconds: int | None = Field(
        default=None, ge=0, le=86_400, description="How long it lasted"
    )
    characters: int | None = Field(
        default=None,
        ge=0,
        le=10_000_000,
        description="How many characters were copied or pasted. Never send the text",
    )
    place: SafeText = Field(
        default="", max_length=120, description="Where, such as `Question 3`"
    )


class WarningsCreate(BaseModel):
    items: list[WarningCreate] = Field(
        min_length=1, max_length=MAX_WARNINGS_PER_REQUEST
    )


class WarningsSaved(BaseModel):
    saved: int = Field(
        description="New warnings. Repeats, and the same type within 2.5 seconds, are "
        "left out. Remove all sent warnings from the browser's list in any case"
    )


class OwnWarning(BaseModel):
    """What the candidate sees of a warning. The team's review is never included."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    type: WarningType
    happened_at: datetime
    seconds: int | None
    characters: int | None
    place: str
    explanation: str | None


class OwnWarnings(BaseModel):
    items: list[OwnWarning] = Field(
        description=f"In order of time, at most {MAX_WARNINGS_PER_ATTEMPT}"
    )
    warnings_explained: bool = Field(
        description="True after the explanations were sent or skipped"
    )


class ExplanationCreate(BaseModel):
    warning_id: IdStr
    text: SafeText = Field(
        max_length=MAX_EXPLANATION_LENGTH, description="Empty text counts as skipped"
    )


class ExplanationsCreate(BaseModel):
    items: list[ExplanationCreate] = Field(
        max_length=MAX_WARNINGS_PER_ATTEMPT,
        description="Send an empty list to skip the explanations",
    )


# Contact, mode and submit


class ContactRead(BaseModel):
    state: AttemptState
    server_now: datetime
    deadline_at: datetime = Field(
        description="Moves when an interview continues after a lost connection"
    )


class ModeUpdate(BaseModel):
    mode: AttemptMode


class SubmitRead(BaseModel):
    state: AttemptState
    submitted_at: datetime
    warnings_to_explain: int = Field(
        description="Open the explanation screen when it is more than 0"
    )


# AI output


class SuggestedCriterionMark(BaseModel):
    number: int = Field(description="Of the line in `criteria`")
    score: int | None = Field(description="0 to 100, or null when it cannot be seen")
    reason: str
    quote: str = Field(description="The candidate's exact words, or empty")
    picture: int | None = Field(
        description="Number of the picture that shows it best, from 1, or null"
    )


class SuggestedResult(BaseModel):
    marks: list[SuggestedCriterionMark]


class SuggestedMark(BaseModel):
    """What the AI answers. It has no field for a decision."""

    score: int = Field(description="0 to 100")
    reason: str
    quote: str = Field(description="Exact words from the answer")
    covered_points: list[int] = Field(
        description="Numbers of the expected points that the answer covers"
    )
