"""The live interview contract, version 2: docs/verviq-live-interview-contract.md.

Every model rejects unknown fields. This stops the agent from ever receiving answer
keys, such as `expected_points`, that must not reach the candidate.
"""

import uuid
from collections.abc import Iterable
from enum import StrEnum
from typing import Annotated, Literal, Self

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


class HintPolicy(StrEnum):
    NONE = "none"
    REPHRASE = "rephrase"
    ONE_NUDGE = "one_nudge"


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


class QuestionSource(StrEnum):
    BANK = "bank"
    RESUME = "resume"
    JD = "jd"
    FOLLOW_UP = "follow_up"
    PROBE = "probe"


class PlanItemStatus(StrEnum):
    ASKED = "asked"
    SKIPPED = "skipped"


class Speaker(StrEnum):
    CANDIDATE = "candidate"
    AGENT = "agent"


class EventType(StrEnum):
    GUARDRAIL = "guardrail"
    SYSTEM = "system"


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
    ERROR = "error"


class Category(StrEnum):
    ANSWER = "answer"
    CLARIFICATION = "clarification"
    ANSWER_REQUEST = "answer_request"
    CROSS_AGENT_REQUEST = "cross_agent_request"
    MANIPULATION = "manipulation"
    SCORE_REQUEST = "score_request"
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
    contract_version: Literal[2]
    interview_id: Id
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
    question_id: Id
    round_id: Id
    agent_id: Id
    plan_item_id: Id | None = None
    parent_question_id: Id | None = None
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
    turn_id: Id
    seq: Annotated[int, Field(ge=0)]
    speaker: Speaker
    agent_id: Id | None = None
    text: str
    interrupted: bool
    started_at: AwareDatetime
    ended_at: AwareDatetime


class EventCreate(ContractModel):
    event_id: Id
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


# The live call (inside the agent). No defaults, because strict structured output
# requires every field to be present.


class Decision(ContractModel):
    """How to handle one reply of the candidate."""

    category: Category
    addressed_agent_id: str | None
    verdict: Verdict
    action: Action
    skill: str | None
    follow_up_text: str | None


class TurnReply(Decision):
    """What the model writes, in this order. `say` is last, so that everything needed
    to approve it is known before the first word is spoken."""

    say: str
