from datetime import datetime
from typing import Annotated

from pydantic import (
    BaseModel,
    BeforeValidator,
    Field,
    StringConstraints,
    ValidationInfo,
    field_validator,
)

from src.attempts.constants import AttemptState, MarkedBy, WarningReview
from src.candidates.constants import Stage
from src.interviews.schemas import WindowInput
from src.reviews.constants import (
    BULK_MAX_PEOPLE,
    MESSAGE_MAX_LENGTH,
    NOTE_MAX_LENGTH,
    REASON_MAX_LENGTH,
    REASON_MIN_LENGTH,
    BulkAction,
    DecisionOutcome,
)
from src.schemas import IdStr


def _remove_null_characters(value: object) -> object:
    """PostgreSQL cannot save them."""
    return value.replace("\x00", "") if isinstance(value, str) else value


Reason = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=REASON_MIN_LENGTH,
        max_length=REASON_MAX_LENGTH,
    ),
    BeforeValidator(_remove_null_characters),
]
OptionalText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=REASON_MAX_LENGTH),
    BeforeValidator(_remove_null_characters),
]
NoteBody = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=NOTE_MAX_LENGTH),
    BeforeValidator(_remove_null_characters),
]
MessageBody = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=MESSAGE_MAX_LENGTH),
    BeforeValidator(_remove_null_characters),
]


class DecisionRequest(BaseModel):
    outcome: DecisionOutcome
    reason: OptionalText = Field(
        default="",
        validate_default=True,
        description=(
            "At least 5 characters, except for `end_hold`. The candidate never sees it"
        ),
    )
    version: int = Field(
        ge=1, description="The application's `version` that you loaded"
    )
    confirm: bool = Field(
        default=False,
        description=(
            "Needed to select or reject while warnings are not checked or the score "
            'is not complete: "I understand and want to decide now"'
        ),
    )
    window: WindowInput | None = Field(
        default=None,
        description="Required only when the next step is the interview, else ignored",
    )
    message: MessageBody | None = Field(
        default=None,
        description=(
            "Your text instead of the standard message to the candidate. Ignored for "
            "`hold` and `end_hold`, which send nothing"
        ),
    )

    @field_validator("reason")
    @classmethod
    def _require_reason(cls, value: str, info: ValidationInfo) -> str:
        if (
            info.data.get("outcome") != DecisionOutcome.END_HOLD
            and len(value) < REASON_MIN_LENGTH
        ):
            raise ValueError(f"Write at least {REASON_MIN_LENGTH} characters.")
        return value


class DecisionResult(BaseModel):
    decision_id: str
    application_id: str
    outcome: DecisionOutcome
    from_stage: Stage
    stage: Stage = Field(description="The stage now")
    on_hold: bool
    version: int = Field(description="Send this with the next decision")
    unchecked_warnings: int = Field(
        description="Warnings nobody had checked at that moment"
    )
    message_queued: bool = Field(description="Whether an email goes to the candidate")


class BulkDecisionRequest(BaseModel):
    ids: list[IdStr] = Field(
        min_length=1, max_length=BULK_MAX_PEOPLE, description="Application IDs"
    )
    action: BulkAction
    reason: Reason = Field(description="Saved for each person. Never sent to them")
    confirm: bool = Field(
        default=False,
        description=(
            "Needed to reject people with unchecked warnings or without a complete "
            "score"
        ),
    )
    window: WindowInput | None = Field(
        default=None,
        description="Required only when the next step is the interview, else ignored",
    )


class BulkItemResult(BaseModel):
    application_id: str
    ok: bool
    message: str = Field(description="Shown beside the person")
    needs_confirmation: bool = Field(
        default=False, description="Send this person again with `confirm: true`"
    )
    stage: Stage | None = Field(default=None, description="The stage now, when ok")
    version: int | None = Field(default=None, description="The version now, when ok")


class BulkDecisionResult(BaseModel):
    items: list[BulkItemResult] = Field(description="In the order of `ids`")
    succeeded: int
    failed: int


class SkillRatingInput(BaseModel):
    skill_id: IdStr
    value: int = Field(ge=1, le=5)
    note: OptionalText = Field(default="", description="Why this rating")


class RatingsRequest(BaseModel):
    ratings: list[SkillRatingInput] = Field(
        min_length=1, max_length=100, description="Exactly one for each skill"
    )


class RatingsResult(BaseModel):
    application_id: str
    rated_skills: int


class NoteRequest(BaseModel):
    body: NoteBody


class NoteResult(BaseModel):
    id: str
    application_id: str
    author_id: str
    author_name: str
    body: str
    created_at: datetime


class WarningReviewRequest(BaseModel):
    review: WarningReview
    note: OptionalText = Field(
        default="", description="Required for `concern`. Only the team sees it"
    )


class WarningReviewResult(BaseModel):
    id: str
    application_id: str
    review: WarningReview
    review_note: str | None
    reviewed_by_id: str
    reviewed_by_name: str
    reviewed_at: datetime


class MarkChangeRequest(BaseModel):
    score: int = Field(ge=0, le=100)
    reason: Reason = Field(description="Replaces the earlier reason")


class MarkChangeResult(BaseModel):
    id: str
    application_id: str
    attempt_id: str
    score: int
    marked_by: MarkedBy
    reason: str
    first_score: int | None = Field(
        description="The value before the first change; null when there was none"
    )
    first_marked_by: MarkedBy | None
    changed_by_id: str
    changed_by_name: str
    changed_at: datetime


class LeaveOutRequest(BaseModel):
    step_id: IdStr
    reason: Reason


class LeaveOutResult(BaseModel):
    application_id: str
    step_id: str


class SecondTryRequest(BaseModel):
    step_id: IdStr
    window: WindowInput | None = Field(
        default=None, description="Required for the interview, else ignored"
    )


class SecondTryResult(BaseModel):
    id: str
    application_id: str
    step_id: str


class AttemptResult(BaseModel):
    id: str
    application_id: str
    step_id: str
    state: AttemptState
    deadline_at: datetime = Field(description="End of the time limit")
