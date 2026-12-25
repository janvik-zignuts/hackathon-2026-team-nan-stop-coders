from datetime import datetime
from typing import Annotated, Literal, Self
from zoneinfo import ZoneInfo

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    StringConstraints,
    field_validator,
    model_validator,
)

from src.campaigns.schemas import Notice
from src.questions.constants import InterviewerRole
from src.schemas import IdStr
from src.voice_interviews.constants import (
    DEFAULT_MINUTES,
    MAX_EVENTS_PER_REQUEST,
    MAX_MINUTES,
    MAX_OWN_QUESTIONS,
    MIN_MINUTES,
    BrowserEvent,
    EvaluationStatus,
    InvitationState,
    RecordingMode,
    ReviewResult,
    SessionStatus,
)

ShortText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)
]

# Invitations, for the hiring team


class InvitationQuestion(BaseModel):
    text: ShortText
    skill: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] = (
        Field(
            default="",
            description="Name of a skill of the job. Empty means Communication",
        )
    )
    asked_by: InterviewerRole = InterviewerRole.DOMAIN
    is_practical: bool = Field(
        default=False, description="Answered in the chat or on a shared screen"
    )


class InvitationCreate(BaseModel):
    starts_at: AwareDatetime | None = Field(
        default=None,
        description="Only without a campaign. In a campaign the interview time is used",
    )
    ends_at: AwareDatetime | None = None
    time_zone: str = "Asia/Kolkata"
    minutes: int | None = Field(
        default=None,
        ge=MIN_MINUTES,
        le=MAX_MINUTES,
        description=f"Only without a campaign; {DEFAULT_MINUTES} when left out",
    )
    recording_mode: RecordingMode = RecordingMode.AUDIO
    questions: list[InvitationQuestion] = Field(
        default_factory=list,
        max_length=MAX_OWN_QUESTIONS,
        description="Extra questions for this person. They are always asked",
    )

    @field_validator("time_zone")
    @classmethod
    def _zone_exists(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (KeyError, ValueError, OSError) as exc:
            raise ValueError("Must be an IANA timezone.") from exc
        return value

    @model_validator(mode="after")
    def _times_belong_together(self) -> Self:
        if (self.starts_at is None) != (self.ends_at is None):
            raise ValueError("Send both starts_at and ends_at, or neither.")
        return self


class InvitationRead(BaseModel):
    id: str
    state: InvitationState
    starts_at: datetime
    ends_at: datetime
    time_zone: str
    minutes: int
    recording_mode: RecordingMode
    questions: list[InvitationQuestion]
    consented_at: datetime | None
    is_no_show: bool = Field(description="The time passed and nobody joined")


class InvitationResult(BaseModel):
    invitation: InvitationRead | None


class InvitationCreated(BaseModel):
    invitation: InvitationRead
    url: str = Field(description="Shown only now. It cannot be read again")
    code: str = Field(description="Shown only now. 6 letters and digits")


# The candidate


class InvitationOpen(BaseModel):
    """Either the token of the link or the code from the email."""

    token: SecretStr | None = Field(default=None, max_length=200)
    code: SecretStr | None = Field(default=None, max_length=20)

    @model_validator(mode="after")
    def _one_is_given(self) -> Self:
        if (self.token is None) == (self.code is None):
            raise ValueError("Send either token or code.")
        return self


class InterviewerIntro(BaseModel):
    name: str
    role: InterviewerRole


class ConsentRead(BaseModel):
    is_needed: bool
    version: int
    notice: Notice
    data_notice: Notice | None = Field(description="Only when not accepted before")
    monitoring_notice: Notice | None = Field(description="Only when not accepted yet")


class InterviewInfo(BaseModel):
    state: InvitationState
    first_name: str
    company: str
    job_title: str
    minutes: int
    starts_at: datetime
    ends_at: datetime
    waiting_room_at: datetime = Field(description="When the waiting room opens")
    time_zone: str
    server_now: datetime
    recording_mode: RecordingMode = Field(description="What will really be recorded")
    interviewers: list[InterviewerIntro]
    consent: ConsentRead
    next_steps: str


class ConsentCreate(BaseModel):
    version: int
    accepted: Literal[True]
    monitoring_version: int | None = Field(
        default=None, description="`consent.monitoring_notice.version`, when it is set"
    )


class JoinDetails(BaseModel):
    session_id: str
    url: str = Field(description="LiveKit address")
    token: str = Field(description="Valid for a short time and only for this room")
    is_new: bool = Field(description="False when the candidate joins again")


class CandidateQuestionRead(BaseModel):
    id: str
    asked_by: str = Field(description="Name of the interviewer")
    text: str
    is_answered: bool


class ChatRead(BaseModel):
    id: str
    sender: Literal["candidate", "agent"]
    name: str = Field(description="Empty for the candidate")
    text: str = Field(description="Plain text. Never show it as HTML")
    is_code: bool
    question_id: str | None
    sent_at: datetime


class SessionState(BaseModel):
    session_id: str | None = Field(description="Null before the first join")
    status: SessionStatus | None
    end_reason: str | None
    is_saved: bool = Field(description="Every answer was handed in")
    questions: list[CandidateQuestionRead]
    chat: list[ChatRead]
    server_now: datetime


class BrowserEventCreate(BaseModel):
    id: IdStr = Field(description="Made by the page, so sending twice is safe")
    kind: BrowserEvent
    at: AwareDatetime
    seconds: int | None = Field(default=None, ge=0, le=86_400)
    is_sharing: bool = Field(default=False, description="The screen was shared then")


class BrowserEvents(BaseModel):
    events: list[BrowserEventCreate] = Field(
        min_length=1, max_length=MAX_EVENTS_PER_REQUEST
    )


# Results, for the hiring team


class SessionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    attempt_id: str
    status: SessionStatus
    end_reason: str | None
    recording_mode: RecordingMode
    started_at: datetime | None
    ended_at: datetime | None
    evaluation_status: EvaluationStatus


class SessionList(BaseModel):
    items: list[SessionRead]


class QuestionRead(BaseModel):
    id: str
    position: int
    parent_id: str | None
    asked_by: str = Field(description="Name of the interviewer")
    origin: str
    skill: str
    text: str
    answer: str
    status: str | None = Field(description="asked / answered / unanswered")
    asked_at: datetime
    answered_at: datetime | None


class TranscriptLineRead(BaseModel):
    id: str
    speaker: Literal["candidate", "agent"]
    name: str
    text: str
    was_interrupted: bool
    started_at: datetime
    ended_at: datetime


class TranscriptRead(BaseModel):
    session: SessionRead
    questions: list[QuestionRead]
    lines: list[TranscriptLineRead]
    chat: list[ChatRead]


class EventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    type: str
    category: str
    detail: str
    turn_id: str | None
    happened_at: datetime
    confidence: int | None = Field(description="0 to 100, only for automatic analysis")
    review: ReviewResult | None
    review_note: str | None
    reviewed_at: datetime | None


class EventList(BaseModel):
    items: list[EventRead]


class EventReview(BaseModel):
    review: ReviewResult
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] = ""


Level = Literal["strong", "adequate", "limited", "not_shown"]


class QuestionAssessment(BaseModel):
    turn_id: str
    level: Level
    evidence: str = Field(description="Exact words of the answer")
    reason: str
    missing: str = Field(description="What the answer did not show")


class SkillAssessment(BaseModel):
    skill: str
    level: Level
    evidence: str
    reason: str


class SuggestedEvaluation(BaseModel):
    """What the AI answers. Everything is checked before it is saved."""

    questions: list[QuestionAssessment]
    skills: list[SkillAssessment]
    limitations: list[str]
    summary: str


class EvaluationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    summary: str
    questions: list[QuestionAssessment]
    skills: list[SkillAssessment]
    limitations: list[str]
    hints_used: int
    unanswered: int
    updated_at: datetime


class EvaluationResult(BaseModel):
    status: EvaluationStatus
    evaluation: EvaluationRead | None = Field(
        description="Only when `status` is `ready`. A person makes the decision"
    )
    marks_hidden: bool = Field(
        default=False, description="True until an interviewer has rated the candidate"
    )


class ErrorRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    session_id: str
    component: str
    operation: str
    error_type: str
    message: str
    stack: str
    details: dict[str, str]
    retries: int
    is_recovered: bool
    happened_at: datetime


class ErrorList(BaseModel):
    items: list[ErrorRead]
