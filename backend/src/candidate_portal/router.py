from decimal import Decimal
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    Path,
    Query,
    Response,
    UploadFile,
    status,
)

from src.auth.dependencies import DbSession, Owner, require_permission
from src.auth.schemas import EmailAddress
from src.auth.service import AuthContext
from src.candidate_portal import service
from src.candidate_portal.constants import (
    APPLY_LIMIT,
    LINK_LIMIT,
    SESSION_LIMIT,
    ApplyStatus,
    DeletionStatus,
    PortalMessage,
)
from src.candidate_portal.dependencies import CurrentCandidate, limit_requests
from src.candidate_portal.schemas import (
    ApplicantName,
    ApplicationForm,
    ApplyResult,
    CandidatePage,
    DeletionRequested,
    DeletionRequestRead,
    DeletionResult,
    HelpReply,
    HelpRequestCreate,
    HelpRequestRead,
    LinkRequest,
    NewTimeRequest,
    OwnHelpRequest,
    PhoneNumber,
    PublicCampaign,
    SessionRequest,
)
from src.candidate_portal.utils import clear_candidate_cookie, set_candidate_cookie
from src.candidates.constants import (
    DETAIL_MAX_LENGTH,
    MAX_EXPERIENCE,
    MAX_MARKS,
    MAX_RESUME_SIZE,
    MAX_YEAR,
    MIN_YEAR,
)
from src.exceptions import raise_api_error
from src.pagination import PaginatedData, PaginationParams, pagination_params
from src.schemas import ApiResponse, EmptyData, IdStr, error_responses, success

public_router = APIRouter(prefix="/public", tags=["public"])
candidate_router = APIRouter(prefix="/candidate", tags=["candidate"])
team_router = APIRouter(tags=["candidate requests"])

CanUpdate = Annotated[AuthContext, Depends(require_permission("candidates.update"))]
Page = Annotated[PaginationParams, Depends(pagination_params)]
Slug = Annotated[
    str, Path(min_length=1, max_length=64, description="From the public link")
]

NOT_LOGGED_IN = "Not logged in, or the session has ended"
NO_PERMISSION = (
    "No permission, the account or organisation is not active, or wrong origin"
)
NO_CANDIDATE = (
    "No candidate session, or the person's data was deleted. Offer to send a new link"
)
WRONG_ORIGIN = "The request did not come from the frontend"
NOT_FOUND = "Not found in your organisation"
WRONG_LINK = "Unknown address, a draft, or the organisation is not active"
INVALID = "Validation failed"
TOO_MANY = "Too many requests from this network in the last hour"
CANDIDATE_ONLY = "Requires the candidate cookie. "


# Public


@public_router.get(
    "/campaigns/{slug}",
    operation_id="get_public_campaign",
    summary="Read the apply page",
    description=(
        "Public. `state` decides what to show: the form only when `open`, otherwise a "
        "message. `details` is null unless `open`."
    ),
    responses=error_responses({404: WRONG_LINK, 422: INVALID}),
)
async def get_public_campaign(
    slug: Slug, session: DbSession
) -> ApiResponse[PublicCampaign]:
    try:
        campaign = await service.get_public_campaign(session, slug)
        return success(PortalMessage.CAMPAIGN_FETCHED, campaign)
    except Exception as exc:
        raise_api_error(exc)


@public_router.post(
    "/campaigns/{slug}/applications",
    status_code=status.HTTP_201_CREATED,
    operation_id="apply_to_campaign",
    summary="Apply for a job",
    description=(
        "Public. Send `multipart/form-data`. A new person gets 201 with "
        "`status: created` and the candidate cookie: open the candidate's page. An "
        "email that already applied in this campaign, or that has another application "
        "in progress with this organisation, gets 200 with `status: check_email` and "
        "no cookie: show `Check your email`. The answer is the same in both cases, so "
        "nobody learns where an email applied. Someone who does not meet a rule can "
        "still apply. Send the fields of `details.fields`; others are ignored. A person "
        "applies for one job in a campaign. A refused resume (413, 415) saves nothing."
    ),
    dependencies=[Depends(limit_requests(APPLY_LIMIT))],
    responses={
        200: {
            "model": ApiResponse[ApplyResult],
            "description": "This email already applied for this job. A link was sent to it",
        },
        **error_responses(
            {
                403: WRONG_ORIGIN,
                404: WRONG_LINK,
                409: "Not open. `data.state` is `not_open`, `paused` or `closed`",
                413: "The resume is larger than 5 MB",
                415: "The resume is not a real PDF or DOCX file",
                422: "Validation failed. `data.errors` names each field",
                429: TOO_MANY,
            }
        ),
    },
)
async def apply_to_campaign(
    slug: Slug,
    session: DbSession,
    response: Response,
    name: Annotated[ApplicantName, Form(description="Full name")],
    email: Annotated[EmailAddress, Form(description="Upper and lower case are equal")],
    phone: Annotated[PhoneNumber, Form(description="At least 7 digits")],
    accept_notice: Annotated[
        bool, Form(description="Must be `true`: the data notice was read")
    ] = False,
    degree: Annotated[
        str, Form(max_length=DETAIL_MAX_LENGTH, description="Required when shown")
    ] = "",
    graduation_year: Annotated[
        int | None, Form(ge=MIN_YEAR, le=MAX_YEAR, description="Required when shown")
    ] = None,
    marks_percent: Annotated[
        Decimal | None, Form(ge=0, le=MAX_MARKS, description="Required when shown")
    ] = None,
    experience_years: Annotated[
        Decimal | None, Form(ge=0, le=MAX_EXPERIENCE, description="Required when shown")
    ] = None,
    location: Annotated[
        str,
        Form(max_length=DETAIL_MAX_LENGTH, description="City. Required when shown"),
    ] = "",
    job_id: Annotated[
        IdStr | None,
        Form(description="From `details.jobs`. Required when there is more than one"),
    ] = None,
    resume: Annotated[
        UploadFile | None, File(description="Optional. PDF or DOCX, up to 5 MB")
    ] = None,
) -> ApiResponse[ApplyResult]:
    try:
        form = ApplicationForm(
            name=name,
            email=email,
            phone=phone,
            degree=degree.strip(),
            graduation_year=graduation_year,
            marks_percent=marks_percent,
            experience_years=experience_years,
            location=location.strip(),
            job_id=job_id,
            accept_notice=accept_notice,
        )
        file = None
        # A browser sends an empty part without a name when no file was chosen
        if resume is not None and resume.filename:
            # One byte more than the limit is enough to see that it is too large
            file = (resume.filename, await resume.read(MAX_RESUME_SIZE + 1))
        result, application_id = await service.apply(session, slug, form, file)
        if result.status == ApplyStatus.CHECK_EMAIL or application_id is None:
            response.status_code = status.HTTP_200_OK
            return success(PortalMessage.CHECK_EMAIL, result)
        set_candidate_cookie(response, application_id)
        return success(PortalMessage.APPLIED, result, status.HTTP_201_CREATED)
    except Exception as exc:
        raise_api_error(exc)


@public_router.post(
    "/links",
    operation_id="request_personal_link",
    summary="Ask for a new personal link",
    description=(
        "Public. Always gives the same answer, whether or not the email applied, so "
        "nobody can find out who did. At most one email is sent each minute for each job "
        "the person applied for."
    ),
    dependencies=[Depends(limit_requests(LINK_LIMIT))],
    responses=error_responses({403: WRONG_ORIGIN, 422: INVALID, 429: TOO_MANY}),
)
async def request_personal_link(
    data: LinkRequest, session: DbSession
) -> ApiResponse[EmptyData]:
    try:
        await service.request_link(session, data)
        return success(PortalMessage.LINK_REQUESTED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)


# Candidate


@candidate_router.post(
    "/session",
    operation_id="open_candidate_session",
    summary="Open the candidate's page with a personal link",
    description=(
        "Public: the token is the only credential. Read it from the part of the address "
        "after `#`, so it stays out of server logs. Sets the candidate cookie for 7 "
        "days. The link can be used again until it expires."
    ),
    dependencies=[Depends(limit_requests(SESSION_LIMIT))],
    responses=error_responses(
        {
            401: "The link is not valid or has expired. Offer to send a new one",
            403: WRONG_ORIGIN,
            422: INVALID,
            429: TOO_MANY,
        }
    ),
)
async def open_candidate_session(
    data: SessionRequest, session: DbSession, response: Response
) -> ApiResponse[EmptyData]:
    try:
        application_id = await service.open_session(
            session, data.token.get_secret_value()
        )
        set_candidate_cookie(response, application_id)
        return success(PortalMessage.SESSION_STARTED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)


@candidate_router.post(
    "/logout",
    operation_id="close_candidate_session",
    summary="Leave the candidate's page",
    description="Public. Removes the candidate cookie. Always succeeds.",
    responses=error_responses({403: WRONG_ORIGIN}),
)
async def close_candidate_session(response: Response) -> ApiResponse[EmptyData]:
    try:
        clear_candidate_cookie(response)
        return success(PortalMessage.LOGGED_OUT, EmptyData())
    except Exception as exc:
        raise_api_error(exc)


@candidate_router.get(
    "/me",
    operation_id="get_candidate_page",
    summary="Get my application and the next step",
    description=(
        CANDIDATE_ONLY + "Holds one next step, chosen by the server. Never holds a "
        "score, a reason, or that the application is on hold."
    ),
    responses=error_responses({401: NO_CANDIDATE}),
)
async def get_candidate_page(
    candidate: CurrentCandidate, session: DbSession
) -> ApiResponse[CandidatePage]:
    try:
        page = await service.get_page(session, candidate)
        return success(PortalMessage.PAGE_FETCHED, page)
    except Exception as exc:
        raise_api_error(exc)


@candidate_router.post(
    "/data-notice",
    operation_id="accept_data_notice",
    summary="Accept the data notice",
    description=(
        CANDIDATE_ONLY + "Needed for people the company added. Accepting again changes "
        "nothing."
    ),
    responses=error_responses({401: NO_CANDIDATE, 403: WRONG_ORIGIN}),
)
async def accept_data_notice(
    candidate: CurrentCandidate, session: DbSession
) -> ApiResponse[EmptyData]:
    try:
        await service.accept_data_notice(session, candidate)
        return success(PortalMessage.NOTICE_ACCEPTED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)


@candidate_router.post(
    "/help-requests",
    status_code=status.HTTP_201_CREATED,
    operation_id="create_help_request",
    summary="Ask for help or a human interview",
    description=(
        CANDIDATE_ONLY + "Private: never scored and never sent to AI. The answer comes "
        "by email."
    ),
    responses=error_responses(
        {
            401: NO_CANDIDATE,
            403: WRONG_ORIGIN,
            409: "5 requests already wait for an answer",
            422: INVALID,
        }
    ),
)
async def create_help_request(
    data: HelpRequestCreate, candidate: CurrentCandidate, session: DbSession
) -> ApiResponse[OwnHelpRequest]:
    try:
        request = await service.ask_for_help(session, candidate, data)
        return success(
            PortalMessage.HELP_REQUESTED,
            OwnHelpRequest.model_validate(request),
            status.HTTP_201_CREATED,
        )
    except Exception as exc:
        raise_api_error(exc)


@candidate_router.post(
    "/interview-window/request",
    operation_id="request_interview_time",
    summary="Ask for another interview time",
    description=(
        CANDIDATE_ONLY + "Also after the time has passed. Asking again replaces the "
        "earlier text."
    ),
    responses=error_responses(
        {
            401: NO_CANDIDATE,
            403: WRONG_ORIGIN,
            409: "Not in the interview step, no time was set, or it was already started",
            422: INVALID,
        }
    ),
)
async def request_interview_time(
    data: NewTimeRequest, candidate: CurrentCandidate, session: DbSession
) -> ApiResponse[EmptyData]:
    try:
        await service.ask_for_new_time(session, candidate, data.text)
        return success(PortalMessage.NEW_TIME_REQUESTED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)


@candidate_router.post(
    "/deletion-request",
    operation_id="request_deletion",
    summary="Ask for my data to be deleted",
    description=(
        CANDIDATE_ONLY
        + "The company's owner completes it. Asking again changes nothing."
    ),
    responses=error_responses({401: NO_CANDIDATE, 403: WRONG_ORIGIN}),
)
async def request_deletion(
    candidate: CurrentCandidate, session: DbSession
) -> ApiResponse[DeletionRequested]:
    try:
        await service.ask_for_deletion(session, candidate)
        return success(
            PortalMessage.DELETION_REQUESTED,
            DeletionRequested(status=DeletionStatus.ASKED),
        )
    except Exception as exc:
        raise_api_error(exc)


# Team


@team_router.post(
    "/help-requests/{request_id}/reply",
    operation_id="reply_to_help_request",
    summary="Answer a request for help",
    description=(
        "Requires `candidates.update`. Changes what the request allows and emails the "
        "candidate. Extra time counts only for steps that start later. After `talk`, "
        "the request can still be approved or arranged."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: "Already answered, or the person's data was deleted",
            422: "Validation failed, or `approve` was sent for a human interview",
        }
    ),
)
async def reply_to_help_request(
    request_id: IdStr, data: HelpReply, context: CanUpdate, session: DbSession
) -> ApiResponse[HelpRequestRead]:
    try:
        request = await service.reply_to_help(session, context, request_id, data)
        return success(
            PortalMessage.HELP_ANSWERED, HelpRequestRead.model_validate(request)
        )
    except Exception as exc:
        raise_api_error(exc)


@team_router.get(
    "/deletion-requests",
    operation_id="list_deletion_requests",
    summary="List requests to delete personal data",
    description="Only for the organisation's owner. Newest first.",
    responses=error_responses({401: NOT_LOGGED_IN, 403: NO_PERMISSION, 422: INVALID}),
)
async def list_deletion_requests(
    context: Owner,
    session: DbSession,
    page: Page,
    status: Annotated[
        DeletionStatus | None, Query(description="Only this status")
    ] = None,
) -> ApiResponse[PaginatedData[DeletionRequestRead]]:
    try:
        requests = await service.list_deletion_requests(
            session, context, page, status=status
        )
        return success(PortalMessage.DELETIONS_LISTED, requests)
    except Exception as exc:
        raise_api_error(exc)


@team_router.post(
    "/deletion-requests/{request_id}/complete",
    operation_id="complete_deletion_request",
    summary="Delete a candidate's personal data",
    description=(
        "Only for the organisation's owner. **Cannot be undone.** Removes the name, "
        "contact and form details, resume, answers, marks, warnings, ratings, notes, "
        "reasons and messages of this application, and stops its personal links. The "
        "stage, the decisions and the counts stay. The person gets one last email. "
        "When `resume_deleted` is `false`, send the same request again to remove the "
        "file."
    ),
    responses=error_responses(
        {401: NOT_LOGGED_IN, 403: NO_PERMISSION, 404: NOT_FOUND, 422: INVALID}
    ),
)
async def complete_deletion_request(
    request_id: IdStr, context: Owner, session: DbSession
) -> ApiResponse[DeletionResult]:
    try:
        result = await service.complete_deletion(session, context, request_id)
        return success(
            PortalMessage.DATA_DELETED_WITHOUT_FILE
            if result.resume_deleted is False
            else PortalMessage.DATA_DELETED,
            result,
        )
    except Exception as exc:
        raise_api_error(exc)
