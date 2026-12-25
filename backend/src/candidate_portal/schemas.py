from datetime import date, datetime
from decimal import Decimal
from typing import Annotated
from urllib.parse import urlsplit

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
)

from src.attempts.constants import AttemptMode
from src.auth.schemas import EmailAddress, LinkToken
from src.campaigns.constants import Availability, StepKind
from src.campaigns.schemas import Notice
from src.candidate_portal.constants import (
    TEXT_MAX_LENGTH,
    ApplyStatus,
    DeletionStatus,
    FormField,
    HelpAction,
    HelpStatus,
    HelpType,
    NextStepCode,
    ProgressState,
)
from src.candidates.constants import NAME_MAX_LENGTH, PHONE_MAX_LENGTH
from src.candidates.schemas import clean_line
from src.jobs.schemas import JobDetails

MIN_PHONE_DIGITS = 7
PHONE_CHARACTERS = set("0123456789+-() .")


def _check_name(value: str) -> str:
    name = clean_line(value)
    if not name:
        raise ValueError("Please enter your name.")
    return name


def _check_phone(value: str) -> str:
    phone = clean_line(value)
    digits = sum(character.isdigit() for character in phone)
    if digits < MIN_PHONE_DIGITS or not PHONE_CHARACTERS.issuperset(phone):
        raise ValueError("Please enter a phone number, such as +91 98765 43210.")
    return phone


def _check_meeting_url(value: str) -> str:
    url = value.strip()
    if not url:
        return url
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname or not url.isprintable():
        raise ValueError("The link must start with https://.")
    if any(character.isspace() for character in url):
        raise ValueError("The link must not have spaces.")
    return url


ApplicantName = Annotated[
    str, Field(max_length=NAME_MAX_LENGTH), AfterValidator(_check_name)
]
PhoneNumber = Annotated[
    str, Field(max_length=PHONE_MAX_LENGTH), AfterValidator(_check_phone)
]
# PostgreSQL cannot save the NUL character
FreeText = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, max_length=TEXT_MAX_LENGTH, pattern=r"^[^\x00]*$"
    ),
]
RequiredText = Annotated[FreeText, Field(min_length=1)]


# Public


class PublicStep(BaseModel):
    kind: StepKind
    name: str = Field(description="Such as `SQL test`. A kind can come more than once")
    minutes: int


class PublicJob(JobDetails):
    steps: list[PublicStep] = Field(
        description="What happens after applying for this job, in order"
    )
    has_interview: bool = Field(
        description="Show `You will talk to an AI interviewer, not a person`"
    )
    data_notice: Notice = Field(
        description="Show the one of the chosen job next to the consent box"
    )


class PublicCampaignDetails(BaseModel):
    description: str = Field(
        description="About the campaign. Can be empty. Plain text, never show it as HTML"
    )
    jobs: list[PublicJob] = Field(
        description="The jobs people can apply for. With more than one, let the person "
        "choose and send its `job_id`"
    )
    fields: list[FormField] = Field(
        description="Extra form fields to show. Each one is required. Name, email, "
        "phone and resume are always shown. The same for every job"
    )


class PublicCampaign(BaseModel):
    state: Availability = Field(
        description="Show the form only when `open`. The others have their own message"
    )
    name: str
    organisation_name: str
    opens_on: date | None
    closes_on: date | None = Field(description="The last day people can apply")
    time_zone: str = Field(description="The dates are days in this timezone")
    details: PublicCampaignDetails | None = Field(description="Only when `open`")


class ApplicationForm(BaseModel):
    """The checked form, without the resume."""

    name: str
    email: str
    phone: str
    degree: str
    graduation_year: int | None
    marks_percent: Decimal | None
    experience_years: Decimal | None
    location: str
    job_id: str | None
    accept_notice: bool


class ApplyResult(BaseModel):
    status: ApplyStatus = Field(
        description="`created`: open the candidate's page. `check_email`: this email "
        "already applied for this job, so only a link was sent and nobody is logged in"
    )
    resume_saved: bool | None = Field(
        description="`false`: the application was saved, but the resume was not. Null "
        "when no resume was sent, or with `check_email`"
    )


class LinkRequest(BaseModel):
    slug: str = Field(min_length=1, max_length=64, description="From the apply page")
    email: EmailAddress


# Candidate


class SessionRequest(BaseModel):
    token: LinkToken = Field(description="From the personal link, after `#token=`")


class ProgressStep(BaseModel):
    step_id: str
    kind: StepKind
    name: str = Field(description="Such as `SQL test`. A kind can come more than once")
    minutes: int = Field(description="Time limit, with approved extra time")
    state: ProgressState = Field(
        description="`waiting` until the candidate can start it"
    )


class NextStep(BaseModel):
    code: NextStepCode
    heading: str = Field(description="Ready to show")
    text: str = Field(description="Ready to show under the heading")
    button: str | None = Field(description="Label of the main button, or null for none")
    step_id: str | None = Field(description="The step the button opens")
    attempt_id: str | None = Field(description="The started attempt to continue")
    opens_at: datetime | None = Field(description="Start of the interview time")
    closes_at: datetime | None = Field(description="End of the interview time")
    time_zone: str | None = Field(
        description="Show the interview time in this timezone"
    )
    interview_mode: AttemptMode | None = Field(
        description="Only for an interview. `voice`: the button calls `POST "
        "/candidate/voice-interview/open` and opens the interview page. `text`: it "
        "starts or continues the attempt of `step_id` in writing"
    )
    meeting_url: str | None = Field(
        description="With `human_interview`: what the button opens"
    )
    can_ask_for_time: bool = Field(
        description="Show `Ask for another time`, for "
        "`POST /candidate/interview-window/request`"
    )
    time_requested: bool = Field(
        description="Another time was asked for and the company has not answered"
    )


class OwnHelpRequest(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    type: HelpType
    note: str
    status: HelpStatus
    created_at: datetime


class CandidatePage(BaseModel):
    organisation_name: str
    job_name: str
    campaign_name: str
    first_name: str
    must_accept_data_notice: bool = Field(
        description="Show the data notice first. No step can start before it is accepted"
    )
    data_notice: Notice | None = Field(description="Only when it must be accepted")
    next_step: NextStep
    progress: list[ProgressStep]
    help_request: OwnHelpRequest | None = Field(
        description="The latest request that still waits for an answer"
    )
    deletion_requested: bool


class HelpRequestCreate(BaseModel):
    type: HelpType
    note: FreeText = Field(default="", description="In the candidate's own words")


class NewTimeRequest(BaseModel):
    text: RequiredText = Field(description="Which times suit the candidate")


class DeletionRequested(BaseModel):
    status: DeletionStatus


# Team


class HelpReply(BaseModel):
    action: HelpAction = Field(
        description="`approve` switches on extra time, text only or no camera, "
        "depending on the request. `talk` only sends the reply and can be followed by "
        "another action. `arrange` leaves out the AI interview"
    )
    reply: FreeText = Field(
        default="",
        description="Sent to the candidate. Required for `talk`, otherwise a standard "
        "text is used when it is empty",
    )
    meeting_url: Annotated[
        str, Field(max_length=500), AfterValidator(_check_meeting_url)
    ] = Field(default="", description="Required for `arrange`. An https address")


class HelpRequestRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    application_id: str
    type: HelpType
    note: str
    status: HelpStatus
    reply: str
    meeting_url: str | None
    created_at: datetime


class DeletionRequestRead(BaseModel):
    id: str
    application_id: str
    campaign_id: str
    campaign_name: str
    job_title: str
    name: str | None = Field(description="Null when the data was deleted")
    email: str | None = Field(description="Null when the data was deleted")
    status: DeletionStatus
    created_at: datetime
    done_at: datetime | None


class DeletionResult(BaseModel):
    id: str
    application_id: str
    status: DeletionStatus
    resume_deleted: bool | None = Field(
        description="`false`: file storage did not answer. Send the same request again "
        "to remove the file. Null when there was no resume"
    )
