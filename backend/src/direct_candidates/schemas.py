from collections.abc import Sequence
from datetime import datetime
from typing import Annotated, Self

from pydantic import AfterValidator, BaseModel, Field, model_validator

from src.background_jobs.constants import JobStatus as BackgroundJobStatus
from src.candidates.constants import (
    EMAIL_MAX_LENGTH,
    NAME_MAX_LENGTH,
    PHONE_MAX_LENGTH,
    CandidateSource,
    CandidateType,
    MatchStatus,
    Stage,
)
from src.candidates.schemas import Detail, RawValue, clean_line
from src.candidates.utils import normalise_email
from src.direct_candidates.constants import (
    EMAIL_PATTERN,
    MAX_BULK_ITEMS,
    MAX_IMPORT_ROWS,
    MAX_SKILLS,
    NOTE_MAX_LENGTH,
    ROLE_MAX_LENGTH,
    SKILL_MAX_LENGTH,
    URL_MAX_LENGTH,
    DirectMessage,
    ExperienceBand,
    FoundVia,
    NoticePeriod,
    PreviewKind,
    ReadingStatus,
)
from src.schemas import IdStr
from src.templates.constants import ReadyMadeCode
from src.voice_interviews.schemas import InvitationCreated, InvitationDetails


def _limited(*, min_length: int = 0, max_length: int) -> AfterValidator:
    """One clean line, its length checked after cleaning."""

    def check(value: str) -> str:
        cleaned = clean_line(value)
        if len(cleaned) < min_length:
            raise ValueError("This field is required.")
        if len(cleaned) > max_length:
            raise ValueError(f"Must have at most {max_length} characters.")
        return cleaned

    return AfterValidator(check)


def _check_link(value: str) -> str:
    value = value.strip()
    if value and not value.lower().startswith(("https://", "http://")):
        raise ValueError("Must start with https://")
    if len(value) > URL_MAX_LENGTH:
        raise ValueError(f"Must have at most {URL_MAX_LENGTH} characters.")
    return value


def _check_note(value: str) -> str:
    # Several lines are fine, but not characters PostgreSQL cannot save
    value = value.replace("\x00", "").strip()
    if len(value) > NOTE_MAX_LENGTH:
        raise ValueError(f"Must have at most {NOTE_MAX_LENGTH} characters.")
    return value


Name = Annotated[str, _limited(min_length=1, max_length=NAME_MAX_LENGTH)]
Phone = Annotated[str, _limited(max_length=PHONE_MAX_LENGTH)]
Role = Annotated[str, _limited(max_length=ROLE_MAX_LENGTH)]
Link = Annotated[str, AfterValidator(_check_link)]
Note = Annotated[str, AfterValidator(_check_note)]


def _check_email(value: str) -> str:
    value = normalise_email(value)
    if not EMAIL_PATTERN.fullmatch(value):
        raise ValueError("Enter a complete email.")
    if len(value) > EMAIL_MAX_LENGTH:
        raise ValueError(f"Must have at most {EMAIL_MAX_LENGTH} characters.")
    return value


Email = Annotated[str, AfterValidator(_check_email)]


# Reading a resume


class ReadFields(BaseModel):
    """What the resume says. Empty or null when it does not say it."""

    name: str
    email: str
    phone: str
    city: str
    experience_years: float | None
    experience_band: ExperienceBand | None = Field(
        description="From `experience_years`, ready to preselect"
    )
    current_role: str
    current_company: str
    linkedin_url: str
    portfolio_url: str
    skills: list[str] = Field(description="Show them as `From resume`")


class ReadingQueued(BaseModel):
    reading_id: str = Field(description="Send it as `resume_reading_id` when saving")
    job_id: str = Field(description="The background job, for `GET /background-jobs`")
    status: BackgroundJobStatus


class ReadingRead(BaseModel):
    reading_id: str
    filename: str
    status: ReadingStatus = Field(
        description="`waiting`: poll again. `unreadable`: fill the form by hand; the "
        "file can still be saved. `failed`: the AI could not read it, fill by hand"
    )
    fields: ReadFields | None = Field(description="Only when `ready`")
    is_simulated: bool = Field(description="Read without AI, in demo mode")
    used: bool = Field(description="Already saved with a candidate")


class ReadingList(BaseModel):
    items: list[ReadingRead] = Field(
        description="In the order asked. IDs that are not found are left out"
    )


class ReadingPreview(BaseModel):
    reading_id: str
    filename: str
    kind: PreviewKind = Field(
        description="`pdf`: show `url` in an iframe. `text`: a DOCX, show `text`. "
        "`none`: nothing can be shown"
    )
    url: str | None = Field(
        description="Only for `pdf`. Opens in the browser. Do not save it: it stops "
        "working at `expires_at`"
    )
    expires_at: datetime | None
    text: str = Field(description="Only for `text`: the text read from the file")


class ResumeReadResult(BaseModel):
    """The shape the AI answers in. Contacts found in the text without AI win."""

    name: str
    email: str
    phone: str
    linkedin_url: str
    portfolio_url: str
    city: str
    experience_years: float | None
    current_role: str
    current_company: str
    skills: list[str]


# Adding people


class SkillItem(BaseModel):
    name: Annotated[str, _limited(min_length=1, max_length=SKILL_MAX_LENGTH)]
    from_resume: bool = Field(
        default=False, description="True: show `From resume`. False: `Added by you`"
    )


def _check_skills(skills: Sequence[SkillItem]) -> None:
    names = [skill.name.casefold() for skill in skills]
    if len(set(names)) != len(names):
        raise ValueError(DirectMessage.SKILL_REPEATED)


class CandidateFields(BaseModel):
    """One person, as HR fills the form. Text is cleaned to one line."""

    resume_reading_id: IdStr | None = Field(
        default=None,
        description="From `POST /resume-readings`. Saves that file as the resume",
    )
    linkedin_url: Link = ""
    portfolio_url: Link = ""
    name: Name
    email: Email
    phone: Phone = ""
    city: Detail = ""
    experience_band: ExperienceBand
    current_role: Role = ""
    current_company: Role = ""
    notice_period: NoticePeriod | None = Field(
        default=None, description="`Can start in`"
    )
    found_via: FoundVia | None = Field(default=None, description="`How they found you`")
    skills: Annotated[list[SkillItem], Field(min_length=1, max_length=MAX_SKILLS)]
    team_note: Note = Field(default="", description="Private to the team")
    consent: bool = Field(
        description="Must be true: the person agreed to share their details"
    )

    @model_validator(mode="after")
    def _check(self) -> Self:
        if not (self.resume_reading_id or self.linkedin_url or self.portfolio_url):
            raise ValueError(DirectMessage.RESUME_OR_LINK)
        if not self.consent:
            raise ValueError(DirectMessage.CONSENT_NEEDED)
        _check_skills(self.skills)
        return self


class CandidateCreate(CandidateFields):
    job_id: IdStr = Field(description="An active job, from `GET /jobs`")
    send_email: bool = Field(
        default=False,
        description="Email the person now: that they were added or, with `interview`, "
        "about the interview",
    )
    interview: InvitationDetails | None = Field(
        default=None,
        description="Schedule the interview in the same step. Then the person is only "
        "added when the interview is possible. Also requires `candidates.update`",
    )


class BulkCreate(BaseModel):
    """Several resumes for one job, each checked by HR."""

    job_id: IdStr
    items: Annotated[
        list[CandidateFields], Field(min_length=1, max_length=MAX_BULK_ITEMS)
    ]


class BulkItemResult(BaseModel):
    index: int = Field(description="Position in `items`, from 0")
    added: bool
    application_id: str | None
    problem: str = Field(description="Ready to show. Empty when added")


class BulkResult(BaseModel):
    items: list[BulkItemResult]
    added: int
    skipped: int


# Importing a list


class ImportRow(BaseModel):
    """One line of the file, as text. The server reads and checks the values."""

    name: RawValue = Field(default="", description="Required")
    email: RawValue = Field(default="", description="Required")
    job: RawValue = Field(default="", description="Required: the job title")
    phone: RawValue = ""
    city: RawValue = ""
    experience: RawValue = Field(
        default="",
        description="Years such as `3`, or a band such as `2 to 4 years`",
    )
    current_role: RawValue = ""
    current_company: RawValue = ""
    can_start_in: RawValue = Field(
        default="", description="`Right away`, or `15`, `30`, `60` or `90` days"
    )
    skills: RawValue = Field(default="", description="Separated by commas")


class ImportRequest(BaseModel):
    rows: Annotated[list[ImportRow], Field(min_length=1, max_length=MAX_IMPORT_ROWS)]


class ImportRowRead(BaseModel):
    row: int = Field(description="Position in the list, from 1")
    name: str
    email: str
    job: str
    job_id: str | None = Field(description="The job found for the title")
    ready: bool
    problems: list[str] = Field(
        description="Ready to show, such as `Needs name` or `Job not found`"
    )


class ImportCheck(BaseModel):
    rows: list[ImportRowRead]
    ready: int
    with_problems: int


class ImportResult(BaseModel):
    added: int
    skipped: int
    skipped_rows: list[ImportRowRead]


# Reading and changing


class PersonRef(BaseModel):
    id: str
    name: str


class CandidateListItem(BaseModel):
    application_id: str
    candidate_id: str
    name: str
    email: str
    type: CandidateType = Field(
        description="`NORMAL`: added without a campaign. `CAMPAIGN`: through one"
    )
    source: CandidateSource
    job: PersonRef = Field(description="The job: `id` and its title as `name`")
    campaign: PersonRef | None
    has_interview: bool = Field(
        description="`NORMAL`: true after `POST /candidates/{application_id}/interview`. "
        "The candidate then works like one of a campaign"
    )
    stage: Stage
    on_hold: bool
    is_closed: bool = Field(description="Selected, rejected or withdrawn")
    match_score: int | None = Field(description="0 to 100, when the resume is read")
    created_at: datetime


class CandidateRead(CandidateListItem):
    phone: str
    city: str
    experience_years: float | None
    experience_band: ExperienceBand | None
    current_role: str
    current_company: str
    notice_period: NoticePeriod | None
    found_via: FoundVia | None
    linkedin_url: str
    portfolio_url: str
    skills: list[SkillItem]
    team_note: str = Field(description="Private. Never show it to the candidate")
    consent_confirmed_at: datetime | None
    has_resume: bool = Field(
        description="Open it with `GET /applications/{id}/resume/link`; the match "
        "with evidence is `GET /applications/{id}/resume`"
    )
    match_status: MatchStatus | None
    added_by: PersonRef | None
    can_change_job: bool = Field(
        description="Only for `NORMAL`, before any test or interview"
    )


class CandidateAdded(CandidateRead):
    email_queued: bool = Field(description="An email to the person is on its way")
    invitation: InvitationCreated | None = Field(
        description="Only when `interview` was sent"
    )


class InterviewFromTemplate(BaseModel):
    template_id: ReadyMadeCode | IdStr = Field(
        description="`id` of a saved template, or `campus`, `lateral` or `sales`. Only "
        "its AI interview is used"
    )


class CandidateUpdate(BaseModel):
    """Send only what changed. `skills`, when sent, replaces the list."""

    job_id: IdStr | None = Field(
        default=None, description="Only before any test or interview"
    )
    name: Name | None = None
    email: Email | None = Field(
        default=None,
        description="A new email means the invite must be sent again",
    )
    phone: Phone | None = None
    city: Detail | None = None
    experience_band: ExperienceBand | None = None
    current_role: Role | None = None
    current_company: Role | None = None
    notice_period: NoticePeriod | None = Field(
        default=None, description="`null` clears it"
    )
    found_via: FoundVia | None = Field(default=None, description="`null` clears it")
    linkedin_url: Link | None = None
    portfolio_url: Link | None = None
    skills: (
        Annotated[list[SkillItem], Field(min_length=1, max_length=MAX_SKILLS)] | None
    ) = None
    team_note: Note | None = None

    @model_validator(mode="after")
    def _check(self) -> Self:
        clearable = {"notice_period", "found_via"}
        for name in self.model_fields_set - clearable:
            if getattr(self, name) is None:
                raise ValueError(f"{name}: {DirectMessage.NOT_NULL}")
        if self.skills is not None:
            _check_skills(self.skills)
        return self
