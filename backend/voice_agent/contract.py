"""The live interview contract, version 4: docs/verviq-live-interview-contract.md.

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


class Place(StrEnum):
    VIRTUAL = "virtual"
    # At the company, on one computer for each interviewer
    IN_PERSON = "in_person"


class RoundType(StrEnum):
    CONVERSATION = "conversation"
    CODING = "coding"
    GROUP_DISCUSSION = "group_discussion"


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
    # Who cut in, who was invited and similar moments of a group discussion
    DISCUSSION = "discussion"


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
    # Wants to stop the whole interview. We always ask before it ends
    END_REQUEST = "end_request"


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


class DiscussionFormat(StrEnum):
    FREE_FLOW = "free_flow"
    # Everyone gives a short opening first
    STRUCTURED = "structured"


class Conclusion(StrEnum):
    CANDIDATE_SUMMARISES = "candidate_summarises"
    MODERATOR_SUMMARISES = "moderator_summarises"
    NONE = "none"


class CandidateStance(StrEnum):
    FREE = "free"
    ASSIGNED_FOR = "assigned_for"
    ASSIGNED_AGAINST = "assigned_against"


class TopicCategory(StrEnum):
    BUSINESS = "business"
    TECHNOLOGY = "technology"
    SOCIAL = "social"
    CURRENT_AFFAIRS = "current_affairs"
    ABSTRACT = "abstract"


class ParticipantTone(StrEnum):
    FRIENDLY = "friendly"
    NEUTRAL = "neutral"
    FORMAL = "formal"
    PASSIONATE = "passionate"


class Stance(StrEnum):
    FOR = "for"
    AGAINST = "against"
    NEUTRAL = "neutral"
    # Argues against whichever side is ahead
    DEVILS_ADVOCATE = "devils_advocate"


class Personality(StrEnum):
    ASSERTIVE = "assertive"
    BALANCED = "balanced"
    RESERVED = "reserved"
    ANALYTICAL = "analytical"
    EMOTIONAL = "emotional"


class Verbosity(StrEnum):
    SHORT = "short"
    MEDIUM = "medium"
    LONG = "long"


class Tendency(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Knowledge(StrEnum):
    BASIC = "basic"
    INFORMED = "informed"
    EXPERT = "expert"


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
    # The agent writes every main question during the call. Then an item is only a place
    # for one: its text is asked when no question could be written
    is_ai_led: bool = False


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
    # Such as "5 to 8 years". Empty when the job does not say it
    experience: str = ""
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
    type: Literal[RoundType.CONVERSATION, RoundType.CODING]
    lead_agent_id: Id
    panel_agent_ids: list[Id] = []
    duration_s: Seconds
    target_questions: Annotated[int, Field(ge=0)]
    max_followups: Annotated[int, Field(ge=0)]
    items: list[PlanItem]
    probe_topics: list[Text] = []
    # AI-led: what the questions of this round can be about
    skills: list[Text] = []


def _check_unique(values: Iterable[object], name: str) -> None:
    items = list(values)
    if len(items) != len(set(items)):
        raise ValueError(f"{name} must be unique.")


class DiscussionModerator(ContractModel):
    """Leads the discussion and never takes a side."""

    participant_id: Id
    display_name: Text
    voice: Text
    tone: ParticipantTone = ParticipantTone.NEUTRAL


class DiscussionParticipant(ContractModel):
    """One AI participant. Its stance is never shown to the candidate."""

    participant_id: Id
    display_name: Text
    voice: Text
    tone: ParticipantTone = ParticipantTone.NEUTRAL
    stance: Stance
    personality: Personality = Personality.BALANCED
    verbosity: Verbosity = Verbosity.MEDIUM
    interrupt_tendency: Tendency = Tendency.MEDIUM
    knowledge: Knowledge = Knowledge.INFORMED
    instructions: Annotated[str, StringConstraints(max_length=500)] = ""


class DiscussionRound(ContractModel):
    """One candidate discusses a topic with 2 to 5 AI participants."""

    round_id: Id
    ord: int
    name: Text
    type: Literal[RoundType.GROUP_DISCUSSION]
    duration_s: Annotated[int, Field(ge=300, le=1200)]
    topic: Annotated[Text, StringConstraints(max_length=200)]
    # Neutral background that the moderator reads out
    brief: Annotated[str, StringConstraints(max_length=1500)] = ""
    category: TopicCategory = TopicCategory.BUSINESS
    format: DiscussionFormat = DiscussionFormat.FREE_FLOW
    conclusion: Conclusion = Conclusion.CANDIDATE_SUMMARISES
    moderator: DiscussionModerator | None = None
    candidate_stance: CandidateStance = CandidateStance.FREE
    # Percent of the speaking time that the candidate should get
    target_share_min: Annotated[int, Field(ge=5, le=80)] = 25
    target_share_max: Annotated[int, Field(ge=5, le=80)] = 35
    invite_after_s: Annotated[int, Field(ge=15, le=180)] = 45
    may_interrupt_candidate: bool = True
    interrupt_candidate_after_s: Annotated[int, Field(ge=30, le=300)] = 60
    # HR may choose a discussion without two opposing sides
    allow_one_sided: bool = False
    participants: Annotated[
        list[DiscussionParticipant], Field(min_length=2, max_length=5)
    ]

    @model_validator(mode="after")
    def _people_can_be_told_apart(self) -> Self:
        everyone: list[DiscussionModerator | DiscussionParticipant] = [
            *self.participants
        ]
        if self.moderator is not None:
            everyone.append(self.moderator)
        _check_unique((one.participant_id for one in everyone), "participant_id")
        _check_unique(
            (one.display_name.casefold() for one in everyone), "Participant name"
        )
        _check_unique((one.voice for one in everyone), "Participant voice")
        stances = {one.stance for one in self.participants}
        if not self.allow_one_sided and not {Stance.FOR, Stance.AGAINST} <= stances:
            raise ValueError("The discussion needs someone for and someone against.")
        if self.target_share_min > self.target_share_max:
            raise ValueError("The target share must go from low to high.")
        return self


AnyRound = Annotated[PlanRound | DiscussionRound, Field(discriminator="type")]


class LivePlan(ContractModel):
    # Version 3 has no group discussion. Plans that were saved with it still run
    contract_version: Literal[3, 4]
    interview_id: Id
    mode: Mode
    language: Literal["en"]
    candidate: PlanCandidate
    job: PlanJob
    company_blurb: str | None = None
    # What happens after the interview, approved for candidates
    next_steps: str = ""
    recording: RecordingMode = RecordingMode.OFF
    # Older plans have no place, and all of them are virtual
    place: Place = Place.VIRTUAL
    settings: PlanSettings
    # Empty only when the plan is nothing but a group discussion
    agents: Annotated[list[PlanAgent], Field(max_length=5)]
    rounds: Annotated[list[AnyRound], Field(min_length=1)]

    @property
    def discussion(self) -> DiscussionRound | None:
        first = self.rounds[0]
        return first if isinstance(first, DiscussionRound) else None

    @property
    def interview_rounds(self) -> list[PlanRound]:
        return [round_ for round_ in self.rounds if isinstance(round_, PlanRound)]

    def interview_part(self) -> Self | None:
        """The plan without its group discussion, or None when nothing else is in it."""
        discussion = self.discussion
        if discussion is None:
            return self
        if not self.interview_rounds:
            return None
        left_s = self.settings.total_duration_s - discussion.duration_s
        settings = self.settings.model_copy(update={"total_duration_s": left_s})
        return self.model_copy(
            update={"rounds": self.interview_rounds, "settings": settings}
        )

    @model_validator(mode="after")
    def _references_are_valid(self) -> Self:
        _check_unique((agent.agent_id for agent in self.agents), "agent_id")
        _check_unique((round_.round_id for round_ in self.rounds), "round_id")
        interview = self.interview_rounds
        _check_unique(
            (item.plan_item_id for round_ in interview for item in round_.items),
            "plan_item_id",
        )
        ords = [round_.ord for round_ in self.rounds]
        _check_unique(ords, "Round ord")
        if ords != sorted(ords):
            raise ValueError("Rounds must be sorted by ord.")

        discussions = [r for r in self.rounds if isinstance(r, DiscussionRound)]
        if discussions:
            self._check_discussion(discussions)
        if self.place is Place.IN_PERSON:
            if discussions:
                raise ValueError("A group discussion is not possible in person.")
            # A computer belongs to a role, so two agents cannot share one
            _check_unique((agent.role_type for agent in self.agents), "role_type")
        if not interview:
            return self
        if not self.agents:
            raise ValueError("The interview needs at least one agent.")

        known = {agent.agent_id for agent in self.agents}
        for round_ in interview:
            _check_unique((item.ord for item in round_.items), "Item ord in a round")
            if not known.issuperset({round_.lead_agent_id, *round_.panel_agent_ids}):
                raise ValueError(f"Round {round_.ord} uses an agent not in the plan.")
            owners = {item.agent_id for item in round_.items} - {None}
            if not known.issuperset(owners):
                raise ValueError(f"Round {round_.ord} has an item without its agent.")
        if all(round_.type is RoundType.CODING for round_ in interview):
            raise ValueError("The plan needs at least one conversation round.")
        return self

    def _check_discussion(self, discussions: list[DiscussionRound]) -> None:
        if self.contract_version < 4:
            raise ValueError("A group discussion needs contract version 4.")
        if len(discussions) > 1 or self.discussion is None:
            raise ValueError("Only one group discussion is possible, as first round.")
        interview = self.interview_rounds
        if interview and self.settings.total_duration_s <= discussions[0].duration_s:
            raise ValueError("The group discussion leaves no time for the interview.")


def names_in_discussion(plan: dict[str, Any]) -> dict[str, str]:
    """IDs and names of the AI participants in a saved plan, with the moderator."""
    return {
        one["participant_id"]: one["display_name"]
        for round_ in plan.get("rounds", [])
        if round_["type"] == RoundType.GROUP_DISCUSSION
        for one in (round_["moderator"], *round_["participants"])
        if one is not None
    }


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


class MicrophoneRequest(ContractModel):
    """In person: which computer should get the microphone now?"""

    epoch: Annotated[int, Field(ge=1)]
    # The computers in the room
    present: list[RoleType]
    # Their microphones gave no sound for a while
    failed: list[RoleType] = Field(default_factory=list)
    # What the hiring team asked for during the call
    wanted: RoleType | None = None


class MicrophoneResult(ContractModel):
    is_owner: bool
    # None: no microphone works
    role: RoleType | None


# In person, the server names and marks each computer. A page cannot change these
STATION_ROLE_ATTRIBUTE = "verviq.station_role"
# "on" for the one live microphone
MICROPHONE_ATTRIBUTE = "verviq.microphone"
# "on" while the hiring team waits for the microphone to move here
MICROPHONE_WANTED_ATTRIBUTE = "verviq.microphone_wanted"
# Role types of the interviewers whose sound this computer plays, with commas
PLAYS_ATTRIBUTE = "verviq.plays"


def station_identity(interview_id: str, role_type: str) -> str:
    return f"station-{interview_id}-{role_type}"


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


class TranscriptPhase(StrEnum):
    GD_OPENING = "gd_opening"
    GD_DISCUSSION = "gd_discussion"
    GD_CONCLUSION = "gd_conclusion"
    INTERVIEW = "interview"


class TurnRecord(_Record):
    kind: Literal["turn"] = "turn"
    seq: Annotated[int, Field(ge=0)]
    speaker: Speaker
    # The interviewer, or the AI participant of a group discussion
    agent_id: Id | None = None
    question_id: Id | None = None
    text: str
    interrupted: bool
    # `candidate`, or the ID of the AI participant who cut in
    interrupted_by: Annotated[str, StringConstraints(max_length=36)] | None = None
    started_at: AwareDatetime
    ended_at: AwareDatetime
    # Empty only from an agent that is older than these fields
    round_id: Id | None = None
    phase: TranscriptPhase | None = None
    # A set phrase, such as a time warning or "you are on mute"
    is_fixed_line: bool = False
    # Pauses between the words. Empty when the speech service gave no times
    longest_pause_ms: Annotated[int, Field(ge=0)] | None = None
    long_pauses: Annotated[int, Field(ge=0)] | None = None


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


class SpeakerSummary(ContractModel):
    # `candidate`, or the ID of an AI participant
    speaker_id: Annotated[str, StringConstraints(max_length=36)]
    name: Text
    is_moderator: bool = False
    speaking_s: Annotated[float, Field(ge=0)]
    # Percent of everything that was said
    share: Annotated[float, Field(ge=0, le=100)]
    turns: Annotated[int, Field(ge=0)]
    interruptions_made: Annotated[int, Field(ge=0)]
    interruptions_received: Annotated[int, Field(ge=0)]


class PointSummary(ContractModel):
    label: Annotated[Text, StringConstraints(max_length=200)]
    speaker_id: Annotated[str, StringConstraints(max_length=36)]
    side: Literal["for", "against", "neutral"]
    rebutted_by: list[str] = []


class DiscussionSummaryRecord(_Record):
    """Facts of a group discussion, for a later assessment. It holds no marks."""

    kind: Literal["discussion_summary"] = "discussion_summary"
    round_id: Id
    topic: Text
    duration_s: Annotated[int, Field(ge=0)]
    has_finished: bool
    speakers: Annotated[list[SpeakerSummary], Field(max_length=7)]
    invites: Annotated[int, Field(ge=0)]
    unanswered_invites: Annotated[int, Field(ge=0)]
    muted_reminders: Annotated[int, Field(ge=0)]
    candidate_points: Annotated[list[PointSummary], Field(max_length=50)]
    # Points of others that the candidate answered
    responded_to: Annotated[list[PointSummary], Field(max_length=50)]
    # None when the candidate was not asked to summarise
    candidate_summarised: bool | None


class LedgerPoint(ContractModel):
    point_id: Annotated[Text, StringConstraints(max_length=20)]
    label: Annotated[Text, StringConstraints(max_length=200)]
    speaker_id: Annotated[str, StringConstraints(max_length=36)]
    side: Literal["for", "against", "neutral"]
    # `record_id` of the turn or the typed message it was said in
    line_id: Id | None = None


class LedgerAnswer(ContractModel):
    """Someone answered a point of another person."""

    point_id: Annotated[Text, StringConstraints(max_length=20)]
    speaker_id: Annotated[str, StringConstraints(max_length=36)]
    line_id: Id | None = None


class LedgerRepeat(ContractModel):
    """The candidate said again what was already in the discussion."""

    label: Annotated[Text, StringConstraints(max_length=200)]
    line_id: Id | None = None


class DiscussionLedgerRecord(_Record):
    """Every point of a group discussion, for a later assessment. It holds no marks."""

    kind: Literal["discussion_ledger"] = "discussion_ledger"
    round_id: Id
    points: Annotated[list[LedgerPoint], Field(max_length=50)]
    answers: Annotated[list[LedgerAnswer], Field(max_length=250)]
    repeats: Annotated[list[LedgerRepeat], Field(max_length=50)]
    # Turns of the candidate that had nothing to do with the topic
    off_topic_line_ids: Annotated[list[Id], Field(max_length=50)]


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
    | DiscussionSummaryRecord
    | DiscussionLedgerRecord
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
    SPEAKING_MUTED = "candidate.speaking_while_muted"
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
    # From the agent, only during a group discussion
    GD_STATE = "discussion.state_changed"
    GD_SPEAKER = "discussion.speaker_changed"
    GD_INVITED = "discussion.candidate_invited"
    GD_MUTED = "discussion.mute_reminder"
    GD_COMPLETED = "discussion.completed"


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


class WrittenQuestion(BaseModel):
    """A main question that the model wrote. No defaults, as above."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    skill: str
    question: str
