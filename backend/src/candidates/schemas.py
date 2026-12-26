from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated

from pydantic import AfterValidator, BaseModel, Field, StringConstraints

from src.candidates.constants import (
    DETAIL_MAX_LENGTH,
    MATCH_NOTE,
    MAX_EXPERIENCE,
    MAX_MARKS,
    MAX_REASON_LENGTH,
    MAX_UPLOAD_ROWS,
    MAX_YEAR,
    MIN_PHONE_DIGITS,
    MIN_REASON_LENGTH,
    MIN_YEAR,
    NAME_MAX_LENGTH,
    PHONE_CHARACTERS,
    PHONE_MAX_LENGTH,
    RAW_VALUE_MAX_LENGTH,
    CandidateMessage,
    MatchResult,
    MatchStatus,
    ResumeFileStatus,
    RowStatus,
    RuleName,
    RuleResult,
)
from src.schemas import IdStr


def clean_line(value: str) -> str:
    """One line without control characters, which PostgreSQL cannot always save."""
    return " ".join("".join(c if c.isprintable() else " " for c in value).split())


def is_phone(value: str) -> bool:
    """The one rule for phone numbers, for candidates and for HR."""
    digits = sum(character.isdigit() for character in value)
    return (
        digits >= MIN_PHONE_DIGITS
        and len(value) <= PHONE_MAX_LENGTH
        and PHONE_CHARACTERS.issuperset(value)
    )


def check_phone(value: str) -> str:
    phone = clean_line(value)
    if not is_phone(phone):
        raise ValueError(CandidateMessage.PHONE_NOT_CORRECT)
    return phone


def _check_optional_phone(value: str) -> str:
    phone = clean_line(value)
    return check_phone(phone) if phone else phone


def _round_to(places: str) -> AfterValidator:
    # The same rounding as the column, so the rule check sees the saved value
    return AfterValidator(lambda value: value.quantize(Decimal(places), ROUND_HALF_UP))


# The length is checked after cleaning
def _clean_text(*, min_length: int = 0, max_length: int) -> AfterValidator:
    def check(value: str) -> str:
        cleaned = clean_line(value)
        if len(cleaned) < min_length:
            raise ValueError("This field is required.")
        if len(cleaned) > max_length:
            raise ValueError(f"Must have at most {max_length} characters.")
        return cleaned

    return AfterValidator(check)


Detail = Annotated[str, _clean_text(max_length=DETAIL_MAX_LENGTH)]
OptionalPhone = Annotated[str, AfterValidator(_check_optional_phone)]
RawValue = Annotated[
    str, Field(max_length=RAW_VALUE_MAX_LENGTH), AfterValidator(clean_line)
]


class ApplicantDetails(BaseModel):
    """What a person gives for one job. Empty means not given."""

    name: Annotated[str, _clean_text(min_length=1, max_length=NAME_MAX_LENGTH)]
    phone: OptionalPhone = Field(default="", description="Empty, or at least 7 digits")
    degree: Detail = ""
    graduation_year: Annotated[int, Field(ge=MIN_YEAR, le=MAX_YEAR)] | None = None
    marks_percent: (
        Annotated[Decimal, Field(ge=0, le=MAX_MARKS), _round_to("0.01")] | None
    ) = None
    experience_years: (
        Annotated[Decimal, Field(ge=0, le=MAX_EXPERIENCE), _round_to("0.1")] | None
    ) = None
    location: Detail = ""


# Upload a list


class UploadRow(BaseModel):
    """One line of the list, as text. The server reads and checks the values."""

    name: RawValue = Field(default="", description="Required, or the row has a problem")
    email: RawValue = Field(
        default="", description="Required, or the row has a problem"
    )
    phone: RawValue = Field(
        default="", description="Empty, or at least 7 digits, else a problem"
    )
    degree: RawValue = ""
    year: RawValue = Field(default="", description="Graduation year, such as `2026`")
    marks: RawValue = Field(default="", description="Percent, such as `78.5` or `78%`")
    experience: RawValue = Field(default="", description="Years, such as `2.5`")
    location: RawValue = ""
    source: RawValue = Field(
        default="",
        description="Where the person came from, such as `REFERRAL`, `LinkedIn` or "
        "`Job portal`. Send `HR_MANUAL` for someone added by hand. Empty means "
        "`CSV_IMPORT`",
    )


class UploadRequest(BaseModel):
    job_id: IdStr | None = Field(
        default=None,
        description="The job everyone in the list is added for. Required when the "
        "campaign has more than one active job",
    )
    rows: list[UploadRow] = Field(
        min_length=1,
        max_length=MAX_UPLOAD_ROWS,
        description="The rows without the header line. Send every value as text, and "
        "an empty text when it is missing",
    )


class UploadRowRead(BaseModel):
    row: int = Field(description="Position in the list, from 1")
    name: str
    email: str
    status: RowStatus
    problems: list[str] = Field(
        description="Ready to show, such as `The name is missing`. Empty when ready"
    )


class UploadCheck(BaseModel):
    rows: list[UploadRowRead]
    ready: int = Field(description="Rows that would be added")
    with_problems: int = Field(description="Rows that would be skipped")


class UploadResult(BaseModel):
    added: int
    skipped: int
    skipped_rows: list[UploadRowRead] = Field(description="Not added, with the reasons")


# Resumes


class ResumeFileRead(BaseModel):
    filename: str
    status: ResumeFileStatus = Field(
        description="`no_match`: nobody in this campaign has this email. `refused`: the "
        "file was not saved"
    )
    reason: str = Field(description="Ready to show. Empty when saved")
    application_id: str | None = Field(description="Whose resume it is, when found")


class ResumeUploadResult(BaseModel):
    files: list[ResumeFileRead] = Field(description="In the order they were sent")
    saved: int
    not_saved: int


class ResumeMatchItem(BaseModel):
    skill_id: str
    skill_name: str
    result: MatchResult
    quote: str = Field(description="The exact line of the resume. Empty when `missing`")


class ResumeRead(BaseModel):
    application_id: str
    filename: str
    size: int = Field(description="Size in bytes")
    uploaded_at: datetime
    match_status: MatchStatus = Field(
        description="`waiting`: being read. `unreadable`: the file has no text, so a "
        "person opens it. `failed`: could not be read, so open the file or run the "
        "match again"
    )
    match_score: int | None = Field(
        description="0 to 100, only when `ready`. Not part of any other score"
    )
    items: list[ResumeMatchItem] = Field(description="One per skill, when `ready`")
    skills_changed: bool = Field(
        description="Skills were added or removed after the match, so run it again"
    )
    is_simulated: bool = Field(description="Matched by words, without AI")
    note: str = Field(default=MATCH_NOTE, description="Show this under the match")


# Rules


class RuleReason(BaseModel):
    rule: RuleName
    result: RuleResult = Field(description="`not_met`, or `unknown` when missing")
    expected: str = Field(description="Ready to show, such as `At least 60%`")
    actual: str = Field(description="The given value. Empty when missing")


Reason = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=MIN_REASON_LENGTH,
        max_length=MAX_REASON_LENGTH,
        # PostgreSQL cannot save this character
        pattern=r"^[^\x00]*$",
    ),
]


class AcceptAnywayRequest(BaseModel):
    reason: Reason = Field(description="Shown to the team, never to the candidate")


class RuleOverrideRead(BaseModel):
    application_id: str
    rule_result: RuleResult = Field(description="Does not change by accepting")
    rule_reasons: list[RuleReason]
    rule_override_reason: str
    rule_override_by: str = Field(description="ID of the person who accepted")
    rule_override_by_name: str


# What the AI answers


class SkillMatch(BaseModel):
    skill_number: int
    result: MatchResult
    quote: str


class ResumeMatchAnswer(BaseModel):
    skills: list[SkillMatch]
