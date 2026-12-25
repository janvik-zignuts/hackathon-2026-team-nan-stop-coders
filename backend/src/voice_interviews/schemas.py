"""Request and response models of the internal API and the dev voice session.

The contract models copy docs/verviq-live-interview-contract.md, version 1. The voice agent
has its own copy, because it runs without this package: tests/voice_interviews compares the two.
"""

from collections.abc import Iterable
from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from src.questions.constants import InterviewerRole
from src.schemas import IdStr
from src.voice_interviews.constants import (
    CompletionStatus,
    Difficulty,
    EndReason,
    EventType,
    HintPolicy,
    Mode,
    PlanItemStatus,
    PlanSourceType,
    QuestionSource,
    RecordingStatus,
    RoleType,
    RoundType,
    Speaker,
)

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Seconds = Annotated[int, Field(gt=0)]


class ContractModel(BaseModel):
    """Unknown fields are refused, so an answer key can never reach the agent."""

    model_config = ConfigDict(extra="forbid", frozen=True)


# Live plan (backend to agent)


class PlanCandidate(ContractModel):
    first_name: Text


class PlanSettings(ContractModel):
    total_duration_s: Seconds
    answer_time_limit_s: Seconds
    silence_prompt_s: tuple[Seconds, Seconds]
    hint_policy: HintPolicy

    @model_validator(mode="after")
    def _silence_prompts_ascend(self) -> Self:
        first, second = self.silence_prompt_s
        if first >= second:
            raise ValueError("silence_prompt_s must go from the shorter to the longer.")
        return self


class PlanAgent(ContractModel):
    agent_id: IdStr
    role_type: RoleType
    display_name: Text
    # Empty means the default voice for the role type
    voice: str = ""
    tone: Literal["friendly", "neutral", "formal"]
    strictness: Literal["low", "medium", "high"]
    focus_skills: list[Text] = []
    instructions: str = ""


class PlanItem(ContractModel):
    plan_item_id: IdStr
    ord: int
    source: PlanSourceType
    text: Text
    skill: Text
    difficulty: Difficulty
    is_mandatory: bool
    time_limit_s: Seconds | None = None


class PlanRound(ContractModel):
    round_id: IdStr
    ord: int
    name: Text
    type: RoundType
    lead_agent_id: IdStr
    panel_agent_ids: list[IdStr] = []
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
    contract_version: Literal[2]
    interview_id: IdStr
    mode: Mode
    language: Text
    candidate: PlanCandidate
    company_blurb: str | None = None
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
        if all(round_.type is RoundType.CODING for round_ in self.rounds):
            raise ValueError("The plan needs at least one conversation round.")
        return self


# Write-back (agent to backend)


class QuestionCreate(ContractModel):
    question_id: IdStr
    round_id: IdStr
    agent_id: IdStr
    plan_item_id: IdStr | None = None
    parent_question_id: IdStr | None = None
    source: QuestionSource
    text: Text
    skill: str | None = None
    difficulty: Difficulty | None = None
    asked_at: AwareDatetime


class AnswerUpdate(ContractModel):
    answer_text: Text
    answered_at: AwareDatetime


class PlanItemUpdate(ContractModel):
    status: PlanItemStatus


class TurnCreate(ContractModel):
    turn_id: IdStr
    seq: Annotated[int, Field(ge=0)]
    speaker: Speaker
    agent_id: IdStr | None = None
    text: str
    interrupted: bool
    started_at: AwareDatetime
    ended_at: AwareDatetime


class EventCreate(ContractModel):
    event_id: IdStr
    type: EventType
    category: Text
    detail: str
    at: AwareDatetime


class LatencySummary(ContractModel):
    """From the end of the candidate's turn to the first agent audio."""

    turns: Annotated[int, Field(ge=0)]
    avg_ms: Annotated[int, Field(ge=0)]
    p95_ms: Annotated[int, Field(ge=0)]
    max_ms: Annotated[int, Field(ge=0)]
    decision_timeouts: Annotated[int, Field(ge=0)]


class InterviewComplete(ContractModel):
    status: CompletionStatus
    end_reason: EndReason
    ended_at: AwareDatetime
    latency_summary: LatencySummary


# Voice session (frontend to backend)


class VoiceSessionRequest(BaseModel):
    interview_id: IdStr | None = Field(
        default=None, description="Empty runs the agent's built-in sample interview"
    )


class VoiceSessionRead(BaseModel):
    url: str = Field(description="LiveKit address for the browser to connect to")
    token: str = Field(description="Joins this one room; works for 10 minutes")
    room: str


# For the team


class RecordingRead(BaseModel):
    status: RecordingStatus = Field(
        description="`recording`: not ready yet, ask again. `removed`: deleted after the "
        "time limit or on request"
    )
    seconds: int | None = Field(description="Length, when `ready`")


class TranscriptLine(BaseModel):
    id: str
    speaker: Speaker
    name: str = Field(description="Ready to show: the interviewer or the candidate")
    asked_by: InterviewerRole | None = Field(description="Null for the candidate")
    text: str = Field(description="Show it as text, never as HTML")
    interrupted: bool = Field(description="The candidate spoke over the interviewer")
    started_at: datetime
    offset_seconds: int = Field(
        description="Position in the recording, or in the call when there is none"
    )


class CallRead(BaseModel):
    """One voice call. After a lost connection there can be several."""

    id: str = Field(description="Send it as `call_id` to play the recording")
    started_at: datetime | None
    ended_at: datetime | None
    end_reason: EndReason | None
    recording: RecordingRead | None = Field(
        description="Null when the candidate did not allow it, or it was never asked"
    )
    lines: list[TranscriptLine] = Field(description="In the order it was said")


class TranscriptRead(BaseModel):
    attempt_id: str
    recording_allowed: bool | None = Field(
        description="The candidate's answer. Null: not asked or not answered"
    )
    calls: list[CallRead] = Field(
        description="Oldest first. Empty when the candidate only typed: show the answers"
    )


class RecordingLink(BaseModel):
    url: str = Field(
        description="For an audio player: left is the interviewer, right the candidate. "
        "Do not save it: it stops working"
    )
    expires_at: datetime
