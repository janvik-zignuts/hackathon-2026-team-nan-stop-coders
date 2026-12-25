from datetime import UTC, datetime
from typing import Annotated
from zoneinfo import available_timezones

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

from src.attempts.constants import AttemptMode, AttemptState
from src.background_jobs import schemas as job_schemas
from src.interviews.constants import (
    MAX_ANSWER_LENGTH,
    MAX_MESSAGE_LENGTH,
    MAX_WINDOW_LENGTH,
    QuestionsStatus,
    TurnKind,
    WindowState,
)
from src.questions.constants import InterviewerRole
from src.questions.schemas import ExpectedPoints, FollowUp, QuestionBody, reject_null


def _remove_null_characters(value: object) -> object:
    """PostgreSQL cannot save them."""
    return value.replace("\x00", "") if isinstance(value, str) else value


AnswerText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=MAX_ANSWER_LENGTH),
    BeforeValidator(_remove_null_characters),
]
MessageBody = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=MAX_MESSAGE_LENGTH),
    BeforeValidator(_remove_null_characters),
]


# Candidate. These never hold expected points, marks or notes


class InterviewProgress(BaseModel):
    now: int = Field(
        description="Number of the current main question, from 1. A follow-up keeps "
        "the number of its question"
    )
    about: int = Field(
        description="How many main questions are planned. Fewer are asked when the "
        "time is up"
    )


class TurnQuestion(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    asked_by: InterviewerRole = Field(description="Which interviewer is speaking")
    kind: TurnKind = Field(
        description="`own_answer` is about the candidate's own test answer. Everyone "
        "who has one gets it"
    )
    body: str = Field(description="The question. Show it as text, never as HTML")


class TurnRead(TurnQuestion):
    answer: str = Field(description="Empty when skipped or not answered yet")
    answered: bool = Field(description="True also when the question was skipped")


class RecordingChoice(BaseModel):
    text: str = Field(description="Show it with the two answers, before the call")
    version: int = Field(description="Send it back with the answer")
    allowed: bool | None = Field(description="Null: not answered yet, so ask")


class RecordingAnswer(BaseModel):
    allowed: bool
    version: int = Field(ge=1, description="The `version` of the text that was read")


class InterviewRead(BaseModel):
    state: AttemptState = Field(
        description="`needs_team`: the connection was lost for more than 10 minutes "
        "and the company decides what happens"
    )
    mode: AttemptMode = Field(description="Never affects the score")
    server_now: datetime = Field(
        description="Use it with `deadline_at` to show the clock, because the "
        "computer's clock can be wrong"
    )
    deadline_at: datetime = Field(
        description="After this time the current question can still be answered, and "
        "no new one is asked"
    )
    turns: list[TurnRead] = Field(
        description="Every question asked so far, in order, with the current one"
    )
    current: TurnQuestion | None = Field(
        description="The question to answer now. Null when the interview is over"
    )
    progress: InterviewProgress
    recording: RecordingChoice | None = Field(
        description="Null when the voice call is never recorded. Nothing is recorded "
        "until the candidate allows it"
    )


class TurnAnswerRequest(BaseModel):
    text: AnswerText = Field(description="Empty text skips the question")
    request_id: Annotated[
        str, StringConstraints(min_length=8, max_length=64, pattern=r"^[\w-]+$")
    ] = Field(
        description="Create one for each answer and keep it when sending again. The "
        "same ID adds nothing and returns the same next question",
        examples=["b7f2a1c4-41"],
    )


class TurnAnswerResult(BaseModel):
    state: AttemptState = Field(description="`submitted` when the interview is over")
    next: TurnQuestion | None = Field(
        description="The next question, or null when the interview is over"
    )
    progress: InterviewProgress


# Questions about the resume. Only for the team


class ResumeQuestionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    skill_id: str
    asked_by: InterviewerRole
    body: str = Field(description="Show it as text, never as HTML")
    follow_up: str
    expected_points: list[str]
    resume_quote: str = Field(description="The resume line it is about")
    edited_at: datetime | None = Field(description="Null while it is all from AI")
    position: int


class ResumeQuestions(BaseModel):
    status: QuestionsStatus = Field(
        description="`off`: this interview has none. `no_resume`: only the must-ask "
        "questions are asked. `not_started`: prepared when the interview time is set"
    )
    items: list[ResumeQuestionRead] = Field(description="In order")
    must_ask: int = Field(description="Questions that everyone gets")
    planned: int = Field(description="Resume questions that fit the approved mix")
    can_edit: bool = Field(description="False once the interview has started")
    job: job_schemas.JobRead | None = Field(
        description="The latest AI request, or null"
    )


class ResumeQuestionUpdate(BaseModel):
    """Send only what changed. No field can be null."""

    asked_by: InterviewerRole | None = Field(
        default=None, description="One of the interviewers of this interview"
    )
    body: QuestionBody | None = None
    follow_up: FollowUp | None = None
    expected_points: ExpectedPoints | None = None

    _not_null = field_validator("*", mode="before")(reject_null)


class SuggestedResumeQuestion(BaseModel):
    """What the AI returns. OpenAI needs every field to be required."""

    skill: str
    asked_by: InterviewerRole
    body: str
    follow_up: str
    expected_points: list[str]
    resume_quote: str


class SuggestedResumeQuestions(BaseModel):
    questions: list[SuggestedResumeQuestion]


# Team


class WindowInput(BaseModel):
    """When a candidate can join the interview."""

    starts_at: AwareDatetime = Field(
        description="With a timezone", examples=["2026-12-27T10:00:00+05:30"]
    )
    ends_at: AwareDatetime = Field(
        description="With a timezone. In the future, after `starts_at`, and at most "
        "60 days after it",
        examples=["2026-12-29T18:00:00+05:30"],
    )
    time_zone: str = Field(
        max_length=64,
        description="IANA timezone shown to the candidate",
        examples=["Asia/Kolkata"],
    )

    @field_validator("ends_at")
    @classmethod
    def _valid_end(cls, value: datetime, info: ValidationInfo) -> datetime:
        if value <= datetime.now(UTC):
            raise ValueError("Must be in the future.")
        # Missing when the start itself is not valid
        starts_at = info.data.get("starts_at")
        if starts_at is not None:
            if value <= starts_at:
                raise ValueError("Must be after the start.")
            if value - starts_at > MAX_WINDOW_LENGTH:
                raise ValueError("Must be at most 60 days after the start.")
        return value

    @field_validator("time_zone")
    @classmethod
    def _known_time_zone(cls, value: str) -> str:
        if value not in available_timezones():
            raise ValueError("Must be an IANA timezone, such as Asia/Kolkata.")
        return value


class WindowUpdate(WindowInput):
    notify: bool = Field(default=True, description="Send the candidate an email")
    message: MessageBody | None = Field(
        default=None,
        description="Edited email text. Leave it out to send the template. The "
        "personal link is added in both cases",
    )


class WindowRead(BaseModel):
    starts_at: datetime
    ends_at: datetime
    time_zone: str = Field(description="IANA timezone shown to the candidate")
    state: WindowState = Field(description="Compared with the server's clock")
    new_time_request: str | None = Field(
        description="The candidate's words when they asked for another time and nobody "
        "has answered. Offering a time clears it"
    )


class WindowResult(BaseModel):
    window: WindowRead | None = Field(description="Null when no time was offered yet")


class WindowSaved(BaseModel):
    window: WindowRead
    message_queued: bool = Field(
        description="False when `notify` is false, or when the same times were "
        "already sent"
    )
