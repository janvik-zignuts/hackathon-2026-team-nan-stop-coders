from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from src.gd_evaluations.constants import (
    Band,
    Competency,
    Confidence,
    Coverage,
    EvaluationStatus,
    Flag,
    Metric,
    ScoringState,
    Unit,
)
from src.recordings.schemas import RecordingRead, SkippedRecording

# What the AI returns


class SuggestedEvidence(BaseModel):
    turn: str
    quote: str
    why: str


class SuggestedCompetency(BaseModel):
    competency: Competency
    evidence: list[SuggestedEvidence]
    rationale: str
    anchor: Literal[1, 3, 5]
    score: Literal[1, 2, 3, 4, 5]


class SuggestedMoment(BaseModel):
    turn: str
    title: str
    why: str


class SuggestedAssessment(BaseModel):
    competencies: list[SuggestedCompetency]
    strengths: list[str]
    improvements: list[str]
    notable_moments: list[SuggestedMoment]


# What is kept of it, after every quote was checked


class CheckedEvidence(BaseModel):
    line_id: str
    quote: str
    why: str


class CheckedCompetency(BaseModel):
    score: int
    anchor: int
    evidence: list[CheckedEvidence]
    rationale: str


class CheckedMoment(BaseModel):
    line_id: str
    title: str
    why: str


class CheckedPass(BaseModel):
    """One pass of the AI. The third one holds only what the first two disagreed on."""

    is_third: bool = False
    competencies: dict[Competency, CheckedCompetency]
    strengths: list[str] = []
    improvements: list[str] = []
    notable_moments: list[CheckedMoment] = []


# For the hiring team

Reason = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=3, max_length=1000)
]


class OverrideUpdate(BaseModel):
    score: Annotated[Decimal, Field(ge=1, le=5, decimal_places=1)] | None = Field(
        description="1 to 5, with at most one decimal. Null takes an earlier change back"
    )
    reason: Reason = Field(description="Needed for every change, also to take one back")


class CountingUpdate(BaseModel):
    is_counted: bool = Field(
        description="False: the discussion does not count in the score of the round"
    )
    reason: Reason


class RubricLevels(BaseModel):
    low: str = Field(description="What a 1 looks like")
    middle: str = Field(description="What a 3 looks like")
    high: str = Field(description="What a 5 looks like")


class RubricCompetency(BaseModel):
    code: Competency
    name: str
    description: str
    weight: int = Field(description="Standard percent of the discussion score")
    levels: RubricLevels


class RubricRead(BaseModel):
    version: int
    competencies: list[RubricCompetency] = Field(description="In the order to show")
    not_scored: list[str] = Field(description="What never changes a score")
    round_weight: int = Field(
        description="Standard percent of the interview round that the discussion gets"
    )
    max_round_weight: int


class MomentRead(BaseModel):
    recording_id: str = Field(description="Ask for a playback link of this part")
    offset_ms: int = Field(description="Where to start in this part")


class QuotedLine(BaseModel):
    """A line of the transcript, and where to hear it."""

    line_id: str = Field(
        description="`id` of the line, or of the typed message, in the transcript"
    )
    speaker_id: str | None = Field(description="Null for the candidate")
    name: str
    at: str = Field(description="From the start of the discussion", examples=["04:12"])
    moment: MomentRead | None = Field(
        description="Null when this was not recorded, or the recording is not complete"
    )


class EvidenceRead(QuotedLine):
    quote: str = Field(description="Exact words of the candidate")
    why: str


class NotableMoment(QuotedLine):
    title: str
    why: str


class OverrideRead(BaseModel):
    score: float
    reason: str
    by: str | None
    at: datetime


class CompetencyRead(BaseModel):
    code: Competency
    name: str
    description: str
    weight: int = Field(description="Percent of the overall score")
    score: float = Field(description="1 to 5: what counts, so the override if any")
    original_score: float = Field(description="Before a person changed it")
    ai_scores: list[int] = Field(
        description="Of each pass. A third means they differed"
    )
    ai_score: float
    metric_score: float | None = Field(
        description="From measured facts. Null: only the AI score counts"
    )
    anchor: str = Field(description="The described behaviour that was the closest")
    confidence: Confidence
    needs_review: bool
    evidence: list[EvidenceRead]
    rationale: str
    override: OverrideRead | None


class SignalRead(BaseModel):
    code: Metric
    value: float | None = Field(description="Null: could not be measured")
    unit: Unit = Field(description="For `yes_no`, 1 is yes")
    is_scored: bool = Field(
        description="False: only information, such as speaking speed and pauses"
    )
    competency: Competency | None
    score: float | None
    opportunities: int | None = Field(description="How often it could have happened")


class SpeakingShare(BaseModel):
    """One bar of the chart."""

    speaker_id: str
    name: str
    is_candidate: bool
    is_moderator: bool
    speaking_s: float
    share: float = Field(description="Percent of all speaking time")
    turns: int


class RoundPart(BaseModel):
    """How the discussion counts in the score of the interview round."""

    weight: int = Field(description="Percent. 0: it is only shown")
    mark: int | None = Field(description="The overall score on the scale of 0 to 100")
    is_counted: bool = Field(
        description="False also when there is no score to count, or no round"
    )
    was_excluded: bool = Field(description="A person took it out")
    reason: str = Field(description="Why a person changed it. Can be empty")


class VersionRead(BaseModel):
    version: int
    status: EvaluationStatus
    overall: float | None
    band: Band | None
    model: str
    prompt_version: str
    rubric_version: int
    created_at: datetime
    is_current: bool


class ScoreRead(BaseModel):
    version: int
    status: EvaluationStatus
    rubric_version: int
    created_at: datetime
    overall: float | None = Field(description="1 to 5, with the changes of people")
    original_overall: float | None = Field(description="Before people changed it")
    band: Band | None
    confidence: Confidence | None
    coverage: list[Coverage] = Field(description="What limits the score")
    flags: list[Flag] = Field(description="What a person should look at")
    needs_review: bool
    round: RoundPart
    competencies: list[CompetencyRead] = Field(
        description="Empty unless `status` is `ready`"
    )
    strengths: list[str]
    improvements: list[str]
    signals: list[SignalRead]
    notable_moments: list[NotableMoment]


class DiscussionScoreRead(BaseModel):
    """Everything for the section about the group discussion in a report."""

    state: ScoringState
    marks_hidden: bool = Field(
        description="True: an interviewer has to rate first. `score` is null then"
    )
    can_change: bool
    topic: str
    duration_s: int
    has_finished: bool = Field(description="False when the call ended early")
    target_share_min: int
    target_share_max: int
    speaking: list[SpeakingShare]
    score: ScoreRead | None
    versions: list[VersionRead] = Field(description="Newest first")
    recordings: list[RecordingRead] = Field(
        description="Ask `POST /applications/{id}/recordings/{id}/link` to play one"
    )
    skipped_recordings: list[SkippedRecording]


class ScoringStarted(BaseModel):
    version: int
    status: EvaluationStatus
