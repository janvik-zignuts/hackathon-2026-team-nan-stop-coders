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
from src.group_discussions.schemas import (
    Brief,
    DiscussionIntro,
    DiscussionSetup,
    TopicTitle,
)
from src.proctoring.schemas import ProctoringSetup, ScanTask
from src.questions.constants import InterviewerRole
from src.schemas import IdStr
from src.voice_interviews.constants import (
    DEFAULT_MINUTES,
    MAX_ADDRESS_LENGTH,
    MAX_EVENTS_PER_REQUEST,
    MAX_MINUTES,
    MAX_OWN_QUESTIONS,
    MAX_ROOM_NAME_LENGTH,
    MIN_MINUTES,
    BrowserEvent,
    DiscussionChoice,
    EvaluationStatus,
    InterviewPlace,
    InvitationState,
    LinkUnavailableReason,
    RecordingMode,
    ReviewResult,
    SessionStatus,
)
from voice_agent.contract import TranscriptPhase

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


class InvitationDiscussion(BaseModel):
    """The group discussion of one candidate."""

    choice: DiscussionChoice = Field(
        default=DiscussionChoice.USE_ROUND,
        description="`use_round`: as the interview round says; without a campaign that "
        "is none. `off`: none. `custom`: `setup`",
    )
    setup: DiscussionSetup | None = Field(default=None, description="Only for `custom`")
    topic_id: IdStr | None = Field(
        default=None,
        description="A topic of the bank for this person. It wins over the setup",
    )
    topic: TopicTitle = Field(
        default="", description="Or an own topic for this person, without `topic_id`"
    )
    brief: Brief = Field(default="", description="Background, only with `topic`")

    @model_validator(mode="after")
    def _belongs_together(self) -> Self:
        if (self.choice is DiscussionChoice.CUSTOM) != (self.setup is not None):
            raise ValueError("Send `setup` for a custom discussion, and only then.")
        if self.topic_id is not None and self.topic:
            raise ValueError("Send either topic_id or topic.")
        return self


class InvitationDetails(BaseModel):
    place: InterviewPlace = Field(
        default=InterviewPlace.VIRTUAL,
        description="`virtual`: on the candidate's own computer, with a link and a "
        "code. `in_person`: at the company, on one computer for each interviewer. Then "
        "only the hiring team uses the code",
    )
    address: Annotated[
        str,
        StringConstraints(strip_whitespace=True, max_length=MAX_ADDRESS_LENGTH),
    ] = Field(default="", description="Required for `in_person`, and only for it")
    room_name: Annotated[
        str,
        StringConstraints(strip_whitespace=True, max_length=MAX_ROOM_NAME_LENGTH),
    ] = Field(default="", description="Such as `Room 2`. Only for `in_person`")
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
    group_discussion: InvitationDiscussion = Field(
        default_factory=InvitationDiscussion,
        description="Held first in the same call, inside its minutes",
    )
    proctoring: ProctoringSetup | None = Field(
        default=None,
        description="The box \"Enable proctoring\". Left out: as the interview round "
        "says; without a campaign that is off. Send `settings` only without a campaign",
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

    @model_validator(mode="after")
    def _place_fits(self) -> Self:
        if self.place is InterviewPlace.IN_PERSON:
            if not self.address:
                raise ValueError("Send the address for an in-person interview.")
        elif self.address or self.room_name:
            raise ValueError("Send address and room_name only for in_person.")
        return self


class InvitationCreate(InvitationDetails):
    send_email: bool = Field(
        default=False,
        description="Email the candidate now. In person: time and place, never the "
        "code. Virtual: time, link and code",
    )


class InvitationRead(BaseModel):
    id: str
    state: InvitationState
    place: InterviewPlace
    address: str = Field(description="Empty for `virtual`")
    room_name: str
    code: str | None = Field(
        description="Only for `in_person`, and only for people with "
        "`candidates.update`: type it on each computer. Never give it to the candidate. "
        "Null when it cannot be shown again"
    )
    starts_at: datetime
    ends_at: datetime
    time_zone: str
    minutes: int
    recording_mode: RecordingMode
    questions: list[InvitationQuestion]
    group_discussion: DiscussionSetup | None = Field(
        description="As it was when the invitation was made. Null: none"
    )
    proctoring: ProctoringSetup | None = Field(
        description="As it was when the invitation was made. Null: off, because the "
        "invitation is older than this choice"
    )
    consented_at: datetime | None
    is_no_show: bool = Field(description="The time passed and nobody joined")


class InvitationResult(BaseModel):
    invitation: InvitationRead | None


class InvitationCreated(BaseModel):
    invitation: InvitationRead
    url: str = Field(
        description="Read it again with `GET /applications/{id}/voice-invitation/link`. "
        "Empty for `in_person`"
    )
    code: str = Field(
        description="6 letters and digits. Read it again in the same way as `url`; in "
        "person it is `invitation.code`"
    )
    email_queued: bool = Field(description="An email to the candidate is on its way")


class InvitationEmailResult(BaseModel):
    email_queued: bool = Field(
        description="False when the same email was already sent in this minute"
    )


class InvitationLink(BaseModel):
    url: str
    code: str = Field(description="6 letters and digits")


class InvitationLinkResult(BaseModel):
    link: InvitationLink | None = Field(
        description="Null when `unavailable_reason` is set"
    )
    unavailable_reason: LinkUnavailableReason | None = Field(
        description="`none`: no active invitation. `closed`: the interview has ended or "
        "stopped, or its time has passed. `not_recoverable`: an older invitation that "
        "still works, but whose link cannot be shown again. `in_person`: there is no "
        "link; the code is in `GET /applications/{id}/voice-invitation`. Null: `link` "
        "is set"
    )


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
    proctoring_notice: Notice | None = Field(
        description="Needs its own yes or no, sent as `accept_proctoring`. Null: do not "
        "ask"
    )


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
    needs_camera: bool = Field(
        description="Turn the camera on in the call: for a video recording, or because "
        "they agreed to camera checks"
    )
    interviewers: list[InterviewerIntro]
    discussion: DiscussionIntro | None = Field(
        description="The group discussion that comes first, inside `minutes`. Null: none"
    )
    consent: ConsentRead
    next_steps: str


class ConsentCreate(BaseModel):
    version: int
    accepted: Literal[True]
    monitoring_version: int | None = Field(
        default=None, description="`consent.monitoring_notice.version`, when it is set"
    )
    accept_proctoring: bool | None = Field(
        default=None,
        description="Their answer to `consent.proctoring_notice`. Left out counts as no. "
        "A no never stops the interview",
    )


class JoinDetails(BaseModel):
    session_id: str
    url: str = Field(description="LiveKit address")
    token: str = Field(description="Valid for a short time and only for this room")
    is_new: bool = Field(description="False when the candidate joins again")
    scan: ScanTask | None = Field(
        description="First let them show the room with the camera. Null: the interviewer "
        "is on the way"
    )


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


class RecordedMoment(BaseModel):
    recording_id: str = Field(description="Ask for a playback link of this part")
    offset_ms: int = Field(description="Where to start in this part")


class TranscriptLineRead(BaseModel):
    id: str
    speaker: Literal["candidate", "agent"]
    name: str
    part: Literal["discussion", "interview"]
    speaker_id: str | None = Field(description="Null for the candidate")
    text: str
    was_interrupted: bool
    interrupted_by: str | None = Field(
        description="Name of who cut in. Empty for the candidate, null when unknown"
    )
    started_at: datetime
    ended_at: datetime
    round_id: str | None = Field(description="Null in older interviews")
    phase: TranscriptPhase | None = Field(description="Null in older interviews")
    is_fixed_line: bool = Field(
        description="A set phrase of a group discussion, such as a time warning"
    )
    moment: RecordedMoment | None = Field(
        description="Where to hear it. Null when there is nothing to play"
    )


class DiscussionSpeaker(BaseModel):
    speaker_id: str = Field(description="`candidate`, or an AI participant")
    name: str
    is_moderator: bool
    speaking_s: float
    share: float = Field(description="Percent of all speaking time")
    turns: int
    interruptions_made: int
    interruptions_received: int


class DiscussionPoint(BaseModel):
    label: str
    speaker_id: str
    side: Literal["for", "against", "neutral"]
    rebutted_by: list[str]


class DiscussionResult(BaseModel):
    """Facts of the group discussion for a person to read. AI collected them."""

    is_scored: bool = Field(
        description="True: `GET /voice-interviews/{id}/discussion-evaluation` has the "
        "score, or will have it soon"
    )
    topic: str
    duration_s: int
    has_finished: bool = Field(description="False when the call ended early")
    speakers: list[DiscussionSpeaker]
    invites: int = Field(description="How often someone asked the candidate to speak")
    unanswered_invites: int = Field(
        description="Being muted is counted apart and never here"
    )
    muted_reminders: int
    candidate_points: list[DiscussionPoint]
    responded_to: list[DiscussionPoint] = Field(
        description="Points of others that the candidate answered"
    )
    candidate_summarised: bool | None = Field(description="Null: nobody asked for it")


class TranscriptRead(BaseModel):
    session: SessionRead
    questions: list[QuestionRead]
    lines: list[TranscriptLineRead]
    chat: list[ChatRead]
    discussion: DiscussionResult | None = Field(
        description="Null when there was no group discussion"
    )


class ExportedEntry(BaseModel):
    """A line, a typed message or an event, in the order in which it happened."""

    type: Literal["line", "message", "event"]
    at: datetime
    clock: str = Field(description="From the start of the recording or interview")
    phase: TranscriptPhase | None = None
    role: Literal["candidate", "interviewer", "moderator", "participant"] | None = None
    name: str = ""
    text: str
    was_interrupted: bool = False
    interrupted_by: str | None = None
    recording_id: str | None = None
    offset_ms: int | None = None


class ExportedTranscript(BaseModel):
    version: int = 1
    session_id: str
    started_at: datetime | None
    ended_at: datetime | None
    discussion_topic: str | None
    entries: list[ExportedEntry]


class TranscriptExport(BaseModel):
    filename: str
    mime_type: str
    content: str = Field(description="Save it as a file with the given name")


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
