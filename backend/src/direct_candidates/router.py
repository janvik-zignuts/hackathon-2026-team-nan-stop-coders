from typing import Annotated

from fastapi import APIRouter, Depends, File, Query, UploadFile, status

from src.auth.dependencies import (
    DbSession,
    require_any_permission,
    require_permission,
)
from src.auth.service import AuthContext
from src.campaigns import service as campaign_service
from src.campaigns.schemas import CampaignRead
from src.candidates.constants import CandidateType, Stage
from src.direct_candidates import service
from src.direct_candidates.constants import (
    MAX_READINGS_AT_ONCE,
    SEARCH_MAX_LENGTH,
    DirectMessage,
    ListSort,
)
from src.direct_candidates.schemas import (
    BulkCreate,
    BulkResult,
    CampaignResumesCreate,
    CampaignResumesResult,
    CandidateAdded,
    CandidateCreate,
    CandidateListItem,
    CandidateRead,
    CandidateUpdate,
    HiringSetup,
    ImportCheck,
    ImportRequest,
    ImportResult,
    ReadingList,
    ReadingPreview,
    ReadingQueued,
    ReadingRead,
)
from src.exceptions import raise_api_error
from src.pagination import PaginatedData, PaginationParams, pagination_params
from src.schemas import ApiResponse, IdStr, error_responses, success

router = APIRouter(tags=["direct candidates"])

CanRead = Annotated[AuthContext, Depends(require_permission("candidates.read"))]
CanCreate = Annotated[AuthContext, Depends(require_permission("candidates.create"))]
CanUpdate = Annotated[AuthContext, Depends(require_permission("candidates.update"))]
# The setup is a hidden campaign, so it needs the same permissions as one
CanSeeSetup = Annotated[
    AuthContext, Depends(require_any_permission("campaigns.read", "candidates.read"))
]
CanOpenSetup = Annotated[AuthContext, Depends(require_permission("campaigns.update"))]
Page = Annotated[PaginationParams, Depends(pagination_params)]

NOT_LOGGED_IN = "Not logged in, or the session has ended"
NO_PERMISSION = "No permission for this action"
INVALID = "Validation failed. `data.errors` lists each `field` and `error`"
NOT_FOUND = "Not found in your organisation"
IN_PROGRESS = (
    "The person already has an application in progress: `message` says for which "
    "job, and `data.application_id` is that application. Or they already took part in "
    "this job's hiring process: `data.reason` is `already_took_part`"
)
NO_MESSAGE = (
    " Nothing is sent to the person. They join the hiring process of the job at once "
    "when it is ready, and otherwise wait for it."
)


@router.post(
    "/resume-readings",
    status_code=status.HTTP_202_ACCEPTED,
    operation_id="start_resume_reading",
    summary="Upload a resume and read it",
    description=(
        "Requires `candidates.create`. Send `multipart/form-data` with one `file`: PDF or "
        "DOCX, up to 10 MB. The file is saved and read in the background, and nobody is "
        "added yet. Poll `GET /resume-readings/{reading_id}` until `status` is no longer "
        "`waiting`, then fill the form with `fields`. A phone that could not be read "
        "correctly comes back empty. Send several requests for several "
        "resumes."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            413: "Larger than 10 MB",
            415: "Not a PDF or DOCX file",
            422: INVALID,
        }
    ),
)
async def start_resume_reading(
    context: CanCreate,
    session: DbSession,
    file: Annotated[UploadFile, File(description="PDF or DOCX, up to 10 MB")],
) -> ApiResponse[ReadingQueued]:
    try:
        queued = await service.start_reading(session, context, file)
        return success(DirectMessage.READING_STARTED, queued, status.HTTP_202_ACCEPTED)
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/resume-readings",
    operation_id="list_resume_readings",
    summary="Get several resume readings at once",
    description=(
        "Requires `candidates.create`. For a screen with many resumes: repeat `ids`, "
        "such as `?ids=…&ids=…`, up to 50. Poll while any is `waiting`. IDs that are "
        "not found are left out."
    ),
    responses=error_responses({401: NOT_LOGGED_IN, 403: NO_PERMISSION, 422: INVALID}),
)
async def list_resume_readings(
    context: CanCreate,
    session: DbSession,
    ids: Annotated[
        list[IdStr],
        Query(
            min_length=1,
            max_length=MAX_READINGS_AT_ONCE,
            description="`reading_id` of each resume",
        ),
    ],
) -> ApiResponse[ReadingList]:
    try:
        readings = await service.list_readings(session, context, ids)
        return success(DirectMessage.READINGS_FETCHED, readings)
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/resume-readings/{reading_id}/preview",
    operation_id="preview_resume_reading",
    summary="Show a resume before the person is added",
    description=(
        "Requires `candidates.create`. A PDF comes as a link that opens in the browser, "
        "for an iframe; it works for 5 minutes, so ask again when it ends. A DOCX "
        "cannot be shown by the browser, so its text comes instead. Each preview is "
        "recorded in the history."
    ),
    responses=error_responses(
        {401: NOT_LOGGED_IN, 403: NO_PERMISSION, 404: NOT_FOUND, 422: INVALID}
    ),
)
async def preview_resume_reading(
    reading_id: IdStr, context: CanCreate, session: DbSession
) -> ApiResponse[ReadingPreview]:
    try:
        preview = await service.preview_reading(session, context, reading_id)
        return success(DirectMessage.PREVIEW_READY, preview)
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/resume-readings/{reading_id}",
    operation_id="get_resume_reading",
    summary="Get what was read from a resume",
    description="Requires `candidates.create`.",
    responses=error_responses(
        {401: NOT_LOGGED_IN, 403: NO_PERMISSION, 404: NOT_FOUND, 422: INVALID}
    ),
)
async def get_resume_reading(
    reading_id: IdStr, context: CanCreate, session: DbSession
) -> ApiResponse[ReadingRead]:
    try:
        reading = await service.get_reading(session, context, reading_id)
        return success(DirectMessage.READING_FETCHED, reading)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/candidates",
    status_code=status.HTTP_201_CREATED,
    operation_id="add_direct_candidate",
    summary="Add one person to a job without a campaign",
    description=(
        "Requires `candidates.create`. Needs a resume (`resume_reading_id`) or a "
        "LinkedIn or portfolio link, at least one skill and `consent: true`. The phone is "
        "optional, but must be a correct number when sent. A person "
        "has one application in progress in the organisation, from any channel. "
        "`interview` schedules the voice interview in the same step and also requires "
        "`candidates.update`. `send_email` sends one email: that they were added or, "
        "with `interview`, when and where the interview is. Without both, nothing is "
        "sent. When the interview is refused, the person is not added either."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: "The resume reading was not found",
            409: f"{IN_PROGRESS}; or the resume is still being read, or already used; "
            "or the interview is not possible: `data.reason` as in "
            "`POST /applications/{id}/voice-invitation`",
            422: f"{INVALID}. Also when the job is missing or closed",
        }
    ),
)
async def add_direct_candidate(
    data: CandidateCreate, context: CanCreate, session: DbSession
) -> ApiResponse[CandidateAdded]:
    try:
        candidate = await service.add_candidate(session, context, data)
        return success(DirectMessage.ADDED, candidate, status.HTTP_201_CREATED)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/candidates/bulk",
    operation_id="add_direct_candidates",
    summary="Add several people to one job",
    description=(
        "Requires `candidates.create`. For several resumes read for one job. Each item "
        "has the same rules as adding one person. The answer is 200 even if some were "
        "not added: check `added` and `problem` of each item. A field that is not "
        "correct, such as a phone number, refuses the whole request with 422."
        + NO_MESSAGE
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            422: f"{INVALID}. Also when the job is missing or closed",
        }
    ),
)
async def add_direct_candidates(
    data: BulkCreate, context: CanCreate, session: DbSession
) -> ApiResponse[BulkResult]:
    try:
        result = await service.add_bulk(session, context, data)
        return success(DirectMessage.BULK_DONE, result)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/campaigns/{campaign_id}/candidates/from-resumes",
    operation_id="add_campaign_candidates_from_resumes",
    summary="Add people to a campaign from their resumes",
    description=(
        "Requires `candidates.create`. First read each file with `POST "
        "/resume-readings`, and let HR check the details. The phone is optional, but must "
        "be a correct number when sent. Each new person becomes a "
        "`CAMPAIGN` candidate with that resume, and gets an email with their personal "
        "link. Someone already in this campaign is reported, or gets the file as their "
        "resume with `attach_to_existing`; that sends no email. The answer is 200 even "
        "if nobody was added: check the `status` of each item."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: "The campaign was not found in your organisation",
            409: "The campaign is not published, or its closing date has passed",
            422: f"{INVALID}. Also when the job is not chosen or not in the campaign",
        }
    ),
)
async def add_campaign_candidates_from_resumes(
    campaign_id: IdStr,
    data: CampaignResumesCreate,
    context: CanCreate,
    session: DbSession,
) -> ApiResponse[CampaignResumesResult]:
    try:
        result = await service.add_campaign_resumes(session, context, campaign_id, data)
        return success(DirectMessage.RESUMES_DONE, result)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/candidates/imports/check",
    operation_id="check_candidate_import",
    summary="Check a list before adding it",
    description=(
        "Requires `candidates.create`. Read the CSV or Excel file in the browser, and "
        "send its rows as text. Each row names its job by title. Saves nothing. "
        "Problems: `Needs name`, `Needs email`, `Phone number is not correct`, `Needs "
        "job`, `Job not found`, `Job is closed`, `Already added` (in progress anywhere "
        "in the organisation), `Same email twice`, and `Could not read ...`."
    ),
    responses=error_responses({401: NOT_LOGGED_IN, 403: NO_PERMISSION, 422: INVALID}),
)
async def check_candidate_import(
    data: ImportRequest, context: CanCreate, session: DbSession
) -> ApiResponse[ImportCheck]:
    try:
        result = await service.check_import(session, context, data)
        return success(DirectMessage.ROWS_CHECKED, result)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/candidates/imports/confirm",
    operation_id="confirm_candidate_import",
    summary="Add the ready rows of a list",
    description=(
        "Requires `candidates.create`. Send the same rows as to the check. The rows are "
        "checked again, and only the ready ones are added; `skipped_rows` says why the "
        "others were not." + NO_MESSAGE
    ),
    responses=error_responses({401: NOT_LOGGED_IN, 403: NO_PERMISSION, 422: INVALID}),
)
async def confirm_candidate_import(
    data: ImportRequest, context: CanCreate, session: DbSession
) -> ApiResponse[ImportResult]:
    try:
        result = await service.confirm_import(session, context, data)
        return success(DirectMessage.IMPORTED, result)
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/candidates",
    operation_id="list_all_candidates",
    summary="List candidates of every job and channel",
    description=(
        "Requires `candidates.read`. People added directly and through campaigns. By "
        "default only those in progress; `include_closed` adds selected, rejected and "
        "withdrawn ones."
    ),
    responses=error_responses({401: NOT_LOGGED_IN, 403: NO_PERMISSION, 422: INVALID}),
)
async def list_all_candidates(
    context: CanRead,
    session: DbSession,
    page: Page,
    search: Annotated[
        str | None,
        Query(max_length=SEARCH_MAX_LENGTH, description="Part of the name or email"),
    ] = None,
    job_id: Annotated[IdStr | None, Query(description="Only this job")] = None,
    campaign_id: Annotated[
        IdStr | None, Query(description="Only this campaign")
    ] = None,
    type: Annotated[
        CandidateType | None,
        Query(description="`NORMAL`: added directly. `CAMPAIGN`: through a campaign"),
    ] = None,
    stage: Annotated[Stage | None, Query(description="Only this stage")] = None,
    include_closed: Annotated[
        bool, Query(description="Also selected, rejected and withdrawn")
    ] = False,
    sort: Annotated[
        ListSort, Query(description="`newest` or `name`")
    ] = ListSort.NEWEST,
) -> ApiResponse[PaginatedData[CandidateListItem]]:
    try:
        items, total = await service.list_candidates(
            session,
            context,
            page=page,
            search=search,
            job_id=job_id,
            campaign_id=campaign_id,
            candidate_type=type,
            stage=stage,
            include_closed=include_closed,
            sort=sort,
        )
        return success(
            DirectMessage.LISTED,
            PaginatedData(
                items=items, total=total, page=page.page, page_size=page.page_size
            ),
        )
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/candidates/{application_id}",
    operation_id="get_candidate_profile",
    summary="Get a candidate's profile",
    description=(
        "Requires `candidates.read`. `application_id` comes from the list. For people "
        "from a campaign the extra details are empty. The resume and its match are at "
        "`GET /applications/{application_id}/resume` and `.../resume/link`."
    ),
    responses=error_responses(
        {401: NOT_LOGGED_IN, 403: NO_PERMISSION, 404: NOT_FOUND, 422: INVALID}
    ),
)
async def get_candidate_profile(
    application_id: IdStr, context: CanRead, session: DbSession
) -> ApiResponse[CandidateRead]:
    try:
        candidate = await service.get_candidate(session, context, application_id)
        return success(DirectMessage.FETCHED, candidate)
    except Exception as exc:
        raise_api_error(exc)


@router.patch(
    "/candidates/{application_id}",
    operation_id="update_direct_candidate",
    summary="Change a candidate added without a campaign",
    description=(
        "Requires `candidates.update`. Send only what changed. The job can change only "
        "at `applied` and before any round, and the resume is then matched again. A new "
        "email means the invite must be sent again. A new phone must be a correct number or "
        "empty; the saved one is always accepted."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: "The person came through a campaign, the job can no longer change, "
            "they already took part for the new job (`data.reason` is "
            "`already_took_part`), or another candidate has the email",
            422: f"{INVALID}. Also when the new job is missing or closed",
        }
    ),
)
async def update_direct_candidate(
    application_id: IdStr, data: CandidateUpdate, context: CanUpdate, session: DbSession
) -> ApiResponse[CandidateRead]:
    try:
        candidate = await service.update_candidate(
            session, context, application_id, data
        )
        return success(DirectMessage.UPDATED, candidate)
    except Exception as exc:
        raise_api_error(exc)


# The hiring setup of a job


@router.get(
    "/jobs/{job_id}/setup",
    operation_id="get_job_setup",
    summary="Get the state of a job's setup",
    description=(
        "Requires `campaigns.read` or `candidates.read`. The skills and rounds for people "
        "who are added to the job without a campaign. `campaign_id` is null when nobody "
        "made it yet."
    ),
    responses=error_responses(
        {401: NOT_LOGGED_IN, 403: NO_PERMISSION, 404: NOT_FOUND, 422: INVALID}
    ),
)
async def get_job_setup(
    job_id: IdStr, context: CanSeeSetup, session: DbSession
) -> ApiResponse[HiringSetup]:
    try:
        setup = await service.read_setup(session, context, job_id)
        return success(DirectMessage.SETUP_FETCHED, setup)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/jobs/{job_id}/setup",
    operation_id="open_job_setup",
    summary="Open the setup of a job",
    description=(
        "Requires `campaigns.update`. Returns the setup of the job, and makes an empty "
        "one when there is none. Safe to call again. Fill it with the "
        "`/campaigns/{campaign_id}/...` endpoints: skills, rounds, questions, and "
        "`finalisation` as the last step. The job is then ready: campaigns can pick it, "
        "and everyone who was added to it directly joins at `applied`, without an email."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: "The job is closed",
            422: INVALID,
        }
    ),
)
async def open_job_setup(
    job_id: IdStr, context: CanOpenSetup, session: DbSession
) -> ApiResponse[CampaignRead]:
    try:
        campaign = await service.open_setup(session, context, job_id)
        return success(
            DirectMessage.SETUP_READY_TO_FILL,
            await campaign_service.read_campaign(session, context, campaign),
        )
    except Exception as exc:
        raise_api_error(exc)
