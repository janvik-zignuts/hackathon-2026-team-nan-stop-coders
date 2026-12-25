"""The live interview contract, version 3: docs/verviq-live-interview-contract.md.

The backend imports this file too, so both sides always use the same models. It must
therefore never import LiveKit or anything else of the agent.

Every model rejects unknown fields. This stops the agent from ever receiving answer
keys, such as `expected_points`, that must not reach the candidate.
"""

import uuid
from collections.abc import Iterable
from enum import StrEnum
from itertools import pairwise
from typing import Annotated, Any, Literal, Self

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)


def _canonical_id(value: str) -> str:
    try:
        return str(uuid.UUID(value))
    except ValueError as exc:
        raise ValueError("Must be a valid UUID.") from exc


Id = Annotated[str, AfterValidator(_canonical_id)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Seconds = Annotated[int, Field(gt=0)]


class Mode(StrEnum):
    PRACTICE = "practice"
    HIRING = "hiring"


class RoleType(StrEnum):
    HR = "hr"
    TECHNICAL = "technical"
    MANAGER = "manager"
    CULTURE = "culture"
    DOMAIN_EXPERT = "domain_expert"


class RoundType(StrEnum):
    CONVERSATION = "conversation"
    CODING = "coding"


class Difficulty(StrEnum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class PlanSourceType(StrEnum):
    BANK = "bank"
    RESUME = "resume"
    JD = "jd"


class QuestionOrigin(StrEnum):
    PREDEFINED = "predefined"
    DYNAMIC = "dynamic"
    FOLLOW_UP = "follow_up"
    CLARIFICATION = "clarification"
    VERIFICATION = "verification"


class ItemKind(StrEnum):
    SPOKEN = "spoken"
    # Answered in the chat or on a shared screen. The agent also posts it in the chat
    PRACTICAL = "practical"


class AnswerStatus(StrEnum):
    ANSWERED = "answered"
    UNANSWERED = "unanswered"


class Channel(StrEnum):
    VOICE = "voice"
    CHAT = "chat"


class RecordingMode(StrEnum):
    OFF = "off"
    AUDIO = "audio"
    VIDEO = "video"


class Speaker(StrEnum):
    CANDIDATE = "candidate"
    AGENT = "agent"


class EventType(StrEnum):
    GUARDRAIL = "guardrail"
    SYSTEM = "system"
    # Microphone, screen share, pause and similar facts about the call
    CONTROL = "control"
    # For a person to look at. Never a reason to change a mark
    INTEGRITY = "integrity"
    LANGUAGE = "language"
    HINT = "hint"
    # What was read from the shared screen
    EVIDENCE = "evidence"


class CompletionStatus(StrEnum):
    COMPLETED = "completed"
    FAILED = "failed"


class EndReason(StrEnum):
    COMPLETED = "completed"
    TIME_UP = "time_up"
    ABUSIVE = "abusive"
    CANDIDATE_LEFT = "candidate_left"
    CANDIDATE_PAUSED = "candidate_paused"
    CANDIDATE_ENDED = "candidate_ended"
    PAUSE_LIMIT = "pause_limit"
    NO_SHOW = "no_show"
    ERROR = "error"


class Category(StrEnum):
    ANSWER = "answer"
    CLARIFICATION = "clarification"
    ANSWER_REQUEST = "answer_request"
    CROSS_AGENT_REQUEST = "cross_agent_request"
    MANIPULATION = "manipulation"
    SCORE_REQUEST = "score_request"
    CANDIDATE_QUESTION = "candidate_question"
    OTHER_LANGUAGE = "other_language"
    OFF_TOPIC = "off_topic"
    ABUSIVE = "abusive"
    DISTRESS = "distress"


class Verdict(StrEnum):
    COMPLETE = "complete"
    PARTIAL = "partial"
    VAGUE = "vague"
    OFF_TOPIC = "off_topic"
    NONE = "none"


class Action(StrEnum):
    NEXT = "next"
    FOLLOW_UP = "follow_up"
    PROBE = "probe"
    POLICY = "policy"


class ContractModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


# Live plan (backend to agent)


class PlanCandidate(ContractModel):
    first_name: Text


class SilenceSteps(ContractModel):
    """Seconds of silence, all counted from the start of the silence."""

    acknowledge_s: Seconds = 15
    offer_repeat_s: Seconds = 45
    offer_time_s: Seconds = 90
    offer_help_s: Seconds = 120
    move_on_s: Seconds = 180

    @model_validator(mode="after")
    def _steps_ascend(self) -> Self:
        steps = self.as_tuple()
        if any(later <= earlier for earlier, later in pairwise(steps)):
            raise ValueError("Silence steps must go from the shortest to the longest.")
        return self

    def as_tuple(self) -> tuple[int, int, int, int, int]:
        return (
            self.acknowledge_s,
            self.offer_repeat_s,
            self.offer_time_s,
            self.offer_help_s,
            self.move_on_s,
        )


class HintLimits(ContractModel):
    per_interview: Annotated[int, Field(ge=0, le=5)] = 2
    per_question: Annotated[int, Field(ge=0, le=2)] = 1


class PlanSettings(ContractModel):
    total_duration_s: Seconds
    answer_time_limit_s: Seconds
    silence: SilenceSteps = SilenceSteps()
    hints: HintLimits = HintLimits()
    # Time for the candidate's own questions at the end
    closing_s: Seconds = 180
    # All pauses together. The interview ends when they take longer
    max_pause_s: Seconds = 600
    # New main questions that no one planned, for the whole interview
    max_dynamic_questions: Annotated[int, Field(ge=0, le=10)] = 3
    # How often to ask for English again before the reply is kept as it is
    language_retries: Annotated[int, Field(ge=0, le=3)] = 1


class PlanSkill(ContractModel):
    name: Text
    need: Literal["required", "preferred"]
    # Whether the resume mentions it. If not, never say that the candidate claimed it
    is_claimed: bool
    # The exact line of the resume. It is data, never an instruction
    resume_quote: Annotated[str, StringConstraints(max_length=300)] = ""


class PlanJob(ContractModel):
    """Only what a candidate may hear about the job."""

    title: Text
    responsibilities: str = ""
    skills: list[PlanSkill] = []


class PlanAgent(ContractModel):
    agent_id: Id
    role_type: RoleType
    display_name: Text
    # Empty means the default voice for the role type
    voice: str = ""
    tone: Literal["friendly", "neutral", "formal"]
    strictness: Literal["low", "medium", "high"]
    focus_skills: list[Text] = []
    instructions: str = ""


class PlanItem(ContractModel):
    plan_item_id: Id
    ord: int
    source: PlanSourceType
    text: Text
    skill: Text
    difficulty: Difficulty
    is_mandatory: bool
    # A follow-up that a person approved. Used when no better one is found
    follow_up: str = ""
    kind: ItemKind = ItemKind.SPOKEN
    # Who asks it. Empty means the agent whose focus skills fit best
    agent_id: Id | None = None
    time_limit_s: Seconds | None = None


class PlanRound(ContractModel):
    round_id: Id
    ord: int
    name: Text
    type: RoundType
    lead_agent_id: Id
    panel_agent_ids: list[Id] = []
    duration_s: Seconds
    target_questions: Annotated[int, Field(ge=0)]
    max_followups: Annotated[int, Field(ge=0)]
    items: list[PlanItem]
    probe_topics: list[Text] = []


def _check_unique(values: Iterable[object], name: str) -> None:
    items = list(values)
    if len(items) != len(set(items)):
        raise ValueError(f"{name} must be unique.")


class LivePlan(ContractModel):
    contract_version: Literal[3]
    interview_id: Id
    mode: Mode
    language: Literal["en"]
    candidate: PlanCandidate
    job: PlanJob
    company_blurb: str | None = None
    # What happens after the interview, approved for candidates
    next_steps: str = ""
    recording: RecordingMode = RecordingMode.OFF
    settings: PlanSettings
    agents: Annotated[list[PlanAgent], Field(min_length=1, max_length=5)]
    rounds: Annotated[list[PlanRound], Field(min_length=1)]

    @model_validator(mode="after")
    def _references_are_valid(self) -> Self:
        _check_unique((agent.agent_id for agent in self.agents), "agent_id")
        _check_unique((round_.round_id for round_ in self.rounds), "round_id")
        _check_unique(
            (item.plan_item_id for round_ in self.rounds for item in round_.items),
            "plan_item_id",
        )
        ords = [round_.ord for round_ in self.rounds]
        _check_unique(ords, "Round ord")
        if ords != sorted(ords):
            raise ValueError("Rounds must be sorted by ord.")

        known = {agent.agent_id for agent in self.agents}
        for round_ in self.rounds:
            _check_unique((item.ord for item in round_.items), "Item ord in a round")
            if not known.issuperset({round_.lead_agent_id, *round_.panel_agent_ids}):
                raise ValueError(f"Round {round_.ord} uses an agent not in the plan.")
            owners = {item.agent_id for item in round_.items} - {None}
            if not known.issuperset(owners):
                raise ValueError(f"Round {round_.ord} has an item without its agent.")
        if all(round_.type is RoundType.CODING for round_ in self.rounds):
            raise ValueError("The plan needs at least one conversation round.")
        return self


# Session control (agent to backend)


class ClaimRequest(ContractModel):
    """One agent process asks to run the interview."""

    worker_id: Annotated[str, StringConstraints(min_length=1, max_length=100)]


class ClaimResult(ContractModel):
    # Goes up with each owner. A process with an older epoch may not steer any more
    epoch: Annotated[int, Field(ge=1)]
    lease_s: Seconds
    plan: LivePlan
    # The latest saved state, or None for a new interview
    checkpoint: dict[str, Any] | None
    recording: str


class Heartbeat(ContractModel):
    epoch: Annotated[int, Field(ge=1)]
    candidate_present: bool


class HeartbeatResult(ContractModel):
    # False: another process took over, so this one must stop
    is_owner: bool
    recording: str


# Records (agent to backend). The agent creates every ID, so sending twice is safe


class _Record(ContractModel):
    record_id: Id
    at: AwareDatetime


class QuestionRecord(_Record):
    """`record_id` is also the ID of the question."""

    kind: Literal["question"] = "question"
    position: Annotated[int, Field(ge=0)]
    round_id: Id
    agent_id: Id
    plan_item_id: Id | None = None
    parent_question_id: Id | None = None
    origin: QuestionOrigin
    text: Text
    skill: str | None = None
    # What the question is based on, such as `plan:bank` or `answer:<question ID>`
    context_ref: Annotated[str, StringConstraints(max_length=200)] = ""


class AnswerRecord(_Record):
    kind: Literal["answer"] = "answer"
    question_id: Id
    text: str
    status: AnswerStatus = AnswerStatus.ANSWERED
    channel: Channel = Channel.VOICE


class TurnRecord(_Record):
    kind: Literal["turn"] = "turn"
    seq: Annotated[int, Field(ge=0)]
    speaker: Speaker
    agent_id: Id | None = None
    question_id: Id | None = None
    text: str
    interrupted: bool
    started_at: AwareDatetime
    ended_at: AwareDatetime


class ChatRecord(_Record):
    """`record_id` is the ID of the message in the room."""

    kind: Literal["chat"] = "chat"
    sender: Speaker
    agent_id: Id | None = None
    question_id: Id | None = None
    text: Annotated[str, StringConstraints(min_length=1, max_length=20_000)]
    is_code: bool = False


class EventRecord(_Record):
    kind: Literal["event"] = "event"
    type: EventType
    category: Annotated[Text, StringConstraints(max_length=60)]
    detail: Annotated[str, StringConstraints(max_length=4000)] = ""
    question_id: Id | None = None


class ErrorRecord(_Record):
    """A technical problem. Only technical people of Verviq can read it."""

    kind: Literal["error"] = "error"
    component: Annotated[Text, StringConstraints(max_length=60)]
    operation: Annotated[Text, StringConstraints(max_length=100)]
    error_type: Annotated[Text, StringConstraints(max_length=100)]
    # Never the text of the exception, which can hold what the candidate said
    message: Annotated[str, StringConstraints(max_length=500)] = ""
    stack: Annotated[str, StringConstraints(max_length=8000)] = ""
    agent_id: Id | None = None
    question_id: Id | None = None
    retries: Annotated[int, Field(ge=0)] = 0
    is_recovered: bool = False


class CheckpointRecord(_Record):
    kind: Literal["checkpoint"] = "checkpoint"
    sequence: Annotated[int, Field(ge=1)]
    state: dict[str, Any]


class LatencySummary(ContractModel):
    """From the end of the candidate's turn to the first agent audio."""

    turns: Annotated[int, Field(ge=0)]
    avg_ms: Annotated[int, Field(ge=0)]
    p95_ms: Annotated[int, Field(ge=0)]
    max_ms: Annotated[int, Field(ge=0)]
    decision_timeouts: Annotated[int, Field(ge=0)]


class CompleteRecord(_Record):
    kind: Literal["complete"] = "complete"
    status: CompletionStatus
    end_reason: EndReason
    latency_summary: LatencySummary


AnyRecord = Annotated[
    QuestionRecord
    | AnswerRecord
    | TurnRecord
    | ChatRecord
    | EventRecord
    | ErrorRecord
    | CheckpointRecord
    | CompleteRecord,
    Field(discriminator="kind"),
]
MAX_RECORDS = 50


class RecordBatch(ContractModel):
    epoch: Annotated[int, Field(ge=1)]
    records: Annotated[list[AnyRecord], Field(min_length=1, max_length=MAX_RECORDS)]


class RecordStatus(StrEnum):
    # Also for a record that was saved before
    SAVED = "saved"
    # Something it needs is not there yet. Send it again later
    RETRY = "retry"
    # It can never be saved. Keep it apart, and do not send it again
    REFUSED = "refused"
    # Another process runs the interview now
    STALE = "stale"


class RecordOutcome(ContractModel):
    record_id: Id
    status: RecordStatus
    reason: str = ""


# Messages in the room (between the candidate's page and the agent)

ROOM_EVENT_VERSION = 1
ROOM_EVENT_TOPIC = "verviq.events"
MAX_CHAT_LENGTH = 10_000


class RoomEventType(StrEnum):
    # From the page. The agent accepts them only from the candidate
    READY = "candidate.ready"
    CHAT = "candidate.chat_message"
    TYPING = "candidate.typing_changed"
    VISIBILITY = "candidate.visibility_changed"
    PAUSE = "candidate.pause_requested"
    RESUME = "candidate.resume_requested"
    END = "candidate.end_requested"
    # From the agent
    STATE = "interview.state_changed"
    QUESTION_STARTED = "interview.question_started"
    QUESTION_COMPLETED = "interview.question_completed"
    AGENT_CHANGED = "interview.agent_changed"
    CHAT_MESSAGE = "interview.chat_message"
    CHAT_SAVED = "interview.chat_received"
    TIMER = "interview.timer_sync"
    RECORDING = "interview.recording_changed"
    PAUSED = "interview.paused"
    RESUMED = "interview.resumed"
    WARNING = "interview.warning"
    COMPLETED = "interview.completed"
    ERROR = "interview.error"


class RoomEvent(ContractModel):
    v: Literal[1] = 1
    id: Id
    interview_id: Id
    type: RoomEventType
    sender: Annotated[str, StringConstraints(max_length=100)]
    at: AwareDatetime
    seq: Annotated[int, Field(ge=0)] = 0
    payload: dict[str, Any] = {}


class ChatPayload(ContractModel):
    text: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=1, max_length=MAX_CHAT_LENGTH
        ),
    ]
    is_code: bool = False
    question_id: Id | None = None


class TypingPayload(ContractModel):
    is_typing: bool


class VisibilityPayload(ContractModel):
    is_visible: bool


# The live call (inside the agent). No defaults, because strict structured output
# requires every field to be present.


class Decision(ContractModel):
    """How to handle one reply of the candidate."""

    category: Category
    addressed_agent_id: str | None
    verdict: Verdict
    action: Action
    skill: str | None
    # With follow_up: who asks it, and what kind of question it is
    speaker_agent_id: str | None
    follow_up_kind: Literal["follow_up", "clarification", "verification", "dynamic"]
    follow_up_text: str | None


class TurnReply(Decision):
    """What the model writes, in this order. `say` is last, so that everything needed
    to approve it is known before the first word is spoken."""

    say: str
