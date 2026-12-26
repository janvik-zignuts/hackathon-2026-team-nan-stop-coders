from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, UploadFile, status

from src.auth.dependencies import (
    DbSession,
    require_any_permission,
    require_permission,
)
from src.auth.service import AuthContext
from src.background_jobs.schemas import JobQueued
from src.candidates import service
from src.candidates.constants import MAX_RESUME_FILES, CandidateMessage
from src.candidates.schemas import (
    AcceptAnywayRequest,
    ResumeRead,
    ResumeUploadResult,
    RuleOverrideRead,
    UploadCheck,
    UploadRequest,
    UploadResult,
)
from src.exceptions import raise_api_error
from src.files.schemas import FileLink
from src.schemas import ApiResponse, IdStr, error_responses, success

router = APIRouter(tags=["candidates"])

CanRead = Annotated[
    AuthContext, Depends(require_any_permission("candidates.read", "candidates.review"))
]
CanCreate = Annotated[AuthContext, Depends(require_permission("candidates.create"))]
CanUpdate = Annotated[AuthContext, Depends(require_permission("candidates.update"))]

NOT_LOGGED_IN = "Not logged in, or the session has ended"
NO_PERMISSION = "No permission, or the request did not come from the frontend"
CAMPAIGN_NOT_FOUND = "The campaign was not found in your organisation"
APPLICATION_NOT_FOUND = (
    "Not found in your organisation, or not in a campaign you are assigned to"
)
NO_RESUME = f"{APPLICATION_NOT_FOUND}, or the person has no resume"
INVALID = "Validation failed"


@router.post(
    "/campaigns/{campaign_id}/uploads",
    operation_id="check_candidate_upload",
    summary="Check a list of candidates",
    description=(
        "Requires `candidates.create`. Adds nobody. Send the rows of the pasted text or "
        "CSV file as text, 1 to 1,000. Each row comes back as `ready`, or as `problem` "
        "with every problem in words. Name and email are required. The phone may be "
        "empty, but a number that is not correct is a `problem`. All rows are for one "
        "job: send `job_id` when the campaign has more than one. A person already in "
        "this campaign, or with another application in progress in the organisation, "
        "is a `problem`: a person has one application in progress at a time."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: CAMPAIGN_NOT_FOUND,
            422: "No rows, more than 1,000 rows, a value that is not text, or no job chosen",
        }
    ),
)
async def check_candidate_upload(
    campaign_id: IdStr, data: UploadRequest, context: CanCreate, session: DbSession
) -> ApiResponse[UploadCheck]:
    try:
        result = await service.check_upload(session, context, campaign_id, data)
        return success(CandidateMessage.ROWS_CHECKED, result)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/campaigns/{campaign_id}/uploads/confirm",
    operation_id="confirm_candidate_upload",
    summary="Add the good rows of a list",
    description=(
        "Requires `candidates.create`. Send the same rows again. The server checks them "
        "once more, adds the good ones and skips the others. Each new person gets an "
        "email with a personal link. Sending the list twice adds nobody twice."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: CAMPAIGN_NOT_FOUND,
            409: "The campaign is not published, its closing date has passed, or "
            "someone in the list was added elsewhere at the same moment (nobody is "
            "added; check the list again)",
            422: "No rows, more than 1,000 rows, a value that is not text, or no job chosen",
        }
    ),
)
async def confirm_candidate_upload(
    campaign_id: IdStr, data: UploadRequest, context: CanCreate, session: DbSession
) -> ApiResponse[UploadResult]:
    try:
        result = await service.confirm_upload(session, context, campaign_id, data)
        return success(CandidateMessage.CANDIDATES_ADDED, result)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/campaigns/{campaign_id}/resumes",
    operation_id="upload_candidate_resumes",
    summary="Upload resumes for people in a campaign",
    description=(
        "Requires `candidates.create`. Send `multipart/form-data` with up to 20 `files`, "
        "and repeat the request for more. A file belongs to the person whose email is "
        "its name, such as `meera@mail.example.pdf`. PDF or DOCX, up to 5 MB each. The "
        "answer is 200 even if some files were not saved, so check the `status` of each "
        "file. An earlier resume is replaced, and the match with the skills starts by "
        "itself. A person has one job in a campaign, so `job_id` only narrows the "
        "search."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: CAMPAIGN_NOT_FOUND,
            422: "No files, or more than 20",
        }
    ),
)
async def upload_candidate_resumes(
    campaign_id: IdStr,
    context: CanCreate,
    session: DbSession,
    files: Annotated[
        list[UploadFile],
        File(
            min_length=1,
            max_length=MAX_RESUME_FILES,
            description="Each file is named after an email",
        ),
    ],
    job_id: Annotated[
        IdStr | None, Form(description="Only people who applied for this job")
    ] = None,
) -> ApiResponse[ResumeUploadResult]:
    try:
        result = await service.upload_resumes(
            session, context, campaign_id, files, job_id=job_id
        )
        return success(CandidateMessage.RESUMES_CHECKED, result)
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/applications/{application_id}/resume",
    operation_id="get_application_resume",
    summary="Read how a resume matches the skills",
    description=(
        "Requires `candidates.read`, or `candidates.review` for people in assigned "
        "campaigns. While `match_status` is `waiting`, ask again after a few seconds. "
        "The match is not part of any score."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: "No permission",
            404: NO_RESUME,
            422: INVALID,
        }
    ),
)
async def get_application_resume(
    application_id: IdStr, context: CanRead, session: DbSession
) -> ApiResponse[ResumeRead]:
    try:
        resume = await service.read_resume(session, context, application_id)
        return success(CandidateMessage.RESUME_FETCHED, resume)
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/applications/{application_id}/resume/link",
    operation_id="get_application_resume_link",
    summary="Get a download link for a resume",
    description=(
        "Requires `candidates.read`, or `candidates.review` for people in assigned "
        "campaigns. The link works for 5 minutes, for anyone who has it, so ask for a "
        "new one on each click. Every call is written to the history."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: "No permission",
            404: NO_RESUME,
            422: INVALID,
            503: "File storage is not set up or not available",
        }
    ),
)
async def get_application_resume_link(
    application_id: IdStr, context: CanRead, session: DbSession
) -> ApiResponse[FileLink]:
    try:
        link = await service.create_resume_link(session, context, application_id)
        return success(CandidateMessage.RESUME_LINK_CREATED, link)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/applications/{application_id}/resume/match",
    status_code=status.HTTP_202_ACCEPTED,
    operation_id="match_application_resume",
    summary="Run the resume match again",
    description=(
        "Requires `candidates.update`. Use it when the match failed, or after the skills "
        "changed. The earlier result is removed at once. Follow the job, or read the "
        "resume until `match_status` is no longer `waiting`."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NO_RESUME,
            422: INVALID,
        }
    ),
)
async def match_application_resume(
    application_id: IdStr, context: CanUpdate, session: DbSession
) -> ApiResponse[JobQueued]:
    try:
        queued = await service.start_resume_match(session, context, application_id)
        return success(
            CandidateMessage.RESUME_MATCH_STARTED, queued, status.HTTP_202_ACCEPTED
        )
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/applications/{application_id}/accept-anyway",
    operation_id="accept_application_anyway",
    summary="Accept someone who does not meet a rule",
    description=(
        "Requires `candidates.update`. For `not_met` and `unknown`. Saves the reason and "
        "who accepted. The rule result, the scores and the stage do not change. Sending "
        "it again replaces the reason."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: APPLICATION_NOT_FOUND,
            409: "The person already meets every rule",
            422: "The reason needs at least 5 characters",
        }
    ),
)
async def accept_application_anyway(
    application_id: IdStr,
    data: AcceptAnywayRequest,
    context: CanUpdate,
    session: DbSession,
) -> ApiResponse[RuleOverrideRead]:
    try:
        result = await service.accept_anyway(
            session, context, application_id, data.reason
        )
        return success(CandidateMessage.RULE_ACCEPTED, result)
    except Exception as exc:
        raise_api_error(exc)
