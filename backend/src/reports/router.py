from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, status

from src.auth.dependencies import DbSession, require_any_permission, require_permission
from src.auth.service import AuthContext
from src.background_jobs import schemas as job_schemas
from src.background_jobs.constants import JobStatus
from src.candidates.constants import CandidateSource, CandidateType, RuleResult, Stage
from src.exceptions import raise_api_error
from src.pagination import PaginatedData, PaginationParams, pagination_params
from src.reports import service
from src.reports.constants import ApplicationSort, ReportMessage
from src.reports.schemas import (
    ApplicationAnswers,
    ApplicationDetail,
    ApplicationItem,
    ApplicationRatings,
    ApplicationReport,
    Board,
    CampaignExport,
    Comparison,
    DecisionRead,
    HistoryItem,
    HomeActions,
    NoteRead,
    ReviewedRead,
    ReviewedUpdate,
    WarningList,
)
from src.schemas import ApiResponse, IdStr, error_responses, success

router = APIRouter(tags=["applications"])

# Interviewers have only the second one and see only campaigns they are assigned to
CanOpen = Annotated[
    AuthContext, Depends(require_any_permission("candidates.read", "candidates.review"))
]
CanRead = Annotated[AuthContext, Depends(require_permission("candidates.read"))]
CanUpdate = Annotated[AuthContext, Depends(require_permission("candidates.update"))]
CanCreate = Annotated[AuthContext, Depends(require_permission("reports.create"))]
Page = Annotated[PaginationParams, Depends(pagination_params)]
Search = Annotated[
    str | None, Query(max_length=200, description="Part of a name or email")
]
JobFilter = Annotated[
    IdStr | None, Query(description="Only people who applied for this job")
]

CAN_OPEN = (
    "Requires `candidates.read`, or `candidates.review` for campaigns the person is "
    "assigned to."
)
CAN_READ = "Requires `candidates.read`."
ERRORS = error_responses(
    {
        401: "Not logged in, or the session has ended",
        403: "No permission, or the account or organisation is not active",
        404: "Not found in your organisation, or not assigned to you",
        422: "Validation failed",
    }
)
HOME_ERRORS: dict[int | str, dict[str, Any]] = {
    code: ERRORS[code] for code in (401, 403)
}


@router.get(
    "/campaigns/{campaign_id}/applications",
    operation_id="list_applications",
    summary="List the candidates of a campaign",
    description=(
        f"{CAN_OPEN} Shows the score, open warnings and next action of each person. An "
        "interviewer who has not rated someone gets `score: null` and `marks_hidden: "
        "true` for them, and `sort=score` falls back to `newest` for interviewers. "
        "`needs_action` and `sort=score` look at the newest 5,000 matching people. The "
        "order is a recommendation, not a decision."
    ),
    responses=ERRORS,
)
async def list_applications(
    campaign_id: IdStr,
    context: CanOpen,
    session: DbSession,
    page: Page,
    search: Search = None,
    stage: Annotated[Stage | None, Query(description="Only this stage")] = None,
    on_hold: Annotated[
        bool | None, Query(description="Only people on hold, or only the others")
    ] = None,
    rule_result: Annotated[
        RuleResult | None, Query(description="Whether they meet the rules")
    ] = None,
    job_id: JobFilter = None,
    source: Annotated[
        CandidateSource | None, Query(description="Where the application came from")
    ] = None,
    candidate_type: Annotated[
        CandidateType | None, Query(description="How the person was first added")
    ] = None,
    candidate_source: Annotated[
        CandidateSource | None, Query(description="Where the person first came from")
    ] = None,
    needs_action: Annotated[
        bool | None,
        Query(
            description="True: only people who need this person. For interviewers that "
            "is adding ratings or checking warnings"
        ),
    ] = None,
    include_withdrawn: Annotated[
        bool, Query(description="Also people whose personal data was removed")
    ] = False,
    sort: Annotated[
        ApplicationSort, Query(description="`score`: highest first, no total last")
    ] = ApplicationSort.NEWEST,
) -> ApiResponse[PaginatedData[ApplicationItem]]:
    try:
        applications = await service.list_applications(
            session,
            context,
            campaign_id,
            page,
            search=search,
            stage=stage,
            on_hold=on_hold,
            rule_result=rule_result,
            job_id=job_id,
            source=source,
            candidate_type=candidate_type,
            candidate_source=candidate_source,
            needs_action=needs_action,
            include_withdrawn=include_withdrawn,
            sort=sort,
        )
        return success(ReportMessage.APPLICATIONS_FETCHED, applications)
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/campaigns/{campaign_id}/board",
    operation_id="get_campaign_board",
    summary="Show the candidates by stage",
    description=(
        f"{CAN_READ} One column per stage with the same items as the list, newest "
        "first. A column holds at most 200; `total` counts everyone in the stage. "
        "People whose data was removed are left out."
    ),
    responses=ERRORS,
)
async def get_campaign_board(
    campaign_id: IdStr,
    context: CanRead,
    session: DbSession,
    search: Search = None,
    job_id: JobFilter = None,
) -> ApiResponse[Board]:
    try:
        board = await service.get_board(
            session, context, campaign_id, search=search, job_id=job_id
        )
        return success(ReportMessage.BOARD_FETCHED, board)
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/campaigns/{campaign_id}/export",
    operation_id="export_campaign",
    summary="Export the results as CSV",
    description=(
        f"{CAN_READ} Returns the CSV text inside the usual JSON response; the browser "
        "saves it as a file. At most the newest 5,000 people, without those whose data "
        "was removed. The export is recorded in the audit log."
    ),
    responses=ERRORS,
)
async def export_campaign(
    campaign_id: IdStr, context: CanRead, session: DbSession
) -> ApiResponse[CampaignExport]:
    try:
        export = await service.export_campaign(session, context, campaign_id)
        return success(ReportMessage.EXPORT_CREATED, export)
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/campaigns/{campaign_id}/jobs/{job_id}/compare",
    operation_id="compare_applications",
    summary="Compare candidates side by side",
    description=(
        f"{CAN_READ} Two to four people who applied for the same job: scores, skills with "
        "the best quote, the AI recommendation and the team's ratings. The order is "
        "yours: nobody is ranked. Repeat `ids`, such as `?ids=…&ids=…`."
    ),
    responses={
        **ERRORS,
        **error_responses({422: "Not 2 to 4 people, or someone is not in this job"}),
    },
)
async def compare_applications(
    campaign_id: IdStr,
    job_id: IdStr,
    context: CanRead,
    session: DbSession,
    ids: Annotated[
        list[IdStr], Query(min_length=2, max_length=4, description="Applications")
    ],
) -> ApiResponse[Comparison]:
    try:
        comparison = await service.compare_applications(
            session, context, campaign_id, job_id, ids
        )
        return success(ReportMessage.COMPARED, comparison)
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/home/actions",
    operation_id="list_home_actions",
    summary="List what needs the signed-in person",
    description=(
        f"{CAN_OPEN} Looks at published and paused campaigns. HR gets everyone whose "
        "next action belongs to the team. Interviewers get people to rate and warnings "
        "to check."
    ),
    responses=HOME_ERRORS,
)
async def list_home_actions(
    context: CanOpen, session: DbSession
) -> ApiResponse[HomeActions]:
    try:
        actions = await service.list_home_actions(session, context)
        return success(ReportMessage.ACTIONS_FETCHED, actions)
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/applications/{application_id}",
    operation_id="get_application",
    summary="Open one candidate",
    description=(
        f"{CAN_OPEN} Header, form details, next action, score with its parts, skills "
        "with the best quote, tries, requests to answer and what this person may do. "
        "Interviewers get no requests or approved help, and no marks before rating."
    ),
    responses=ERRORS,
)
async def get_application(
    application_id: IdStr, context: CanOpen, session: DbSession
) -> ApiResponse[ApplicationDetail]:
    try:
        detail = await service.get_application_detail(session, context, application_id)
        return success(ReportMessage.APPLICATION_FETCHED, detail)
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/applications/{application_id}/report",
    operation_id="get_application_report",
    summary="Read the report about one candidate",
    description=(
        f"{CAN_OPEN} The report is made by itself after the last round that counts. "
        "`state` says which page to show; while it is `preparing`, or `is_updating` is "
        "true, load it again every few seconds. Scores come only from the marks. "
        "Interviewers get no text, scores or skills before rating. The answers, notes "
        "and decisions have their own endpoints. 404 also for someone without rounds, "
        "such as a direct candidate without an interview from a template."
    ),
    responses=ERRORS,
)
async def get_application_report(
    application_id: IdStr, context: CanOpen, session: DbSession
) -> ApiResponse[ApplicationReport]:
    try:
        report = await service.get_report(session, context, application_id)
        return success(ReportMessage.REPORT_FETCHED, report)
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/applications/{application_id}/answers",
    operation_id="get_application_answers",
    summary="Read the test answers and the interview",
    description=(
        f"{CAN_OPEN} Every try, with `attempt.counted` on the one used for the score. "
        "For an interviewer who has not rated yet, `marks_hidden` is true and marks and "
        "correct options are null. Each opening is recorded in the history."
    ),
    responses=ERRORS,
)
async def get_application_answers(
    application_id: IdStr, context: CanOpen, session: DbSession
) -> ApiResponse[ApplicationAnswers]:
    try:
        answers = await service.get_answers(session, context, application_id)
        return success(ReportMessage.ANSWERS_FETCHED, answers)
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/applications/{application_id}/warnings",
    operation_id="list_application_warnings",
    summary="List the warnings of a candidate",
    description=(
        f"{CAN_OPEN} What the browser noticed, with the candidate's explanation and the "
        "team's review. A warning is not proof and never changes a mark."
    ),
    responses=ERRORS,
)
async def list_application_warnings(
    application_id: IdStr, context: CanOpen, session: DbSession
) -> ApiResponse[WarningList]:
    try:
        warnings = await service.list_warnings(session, context, application_id)
        return success(ReportMessage.WARNINGS_FETCHED, warnings)
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/applications/{application_id}/ratings",
    operation_id="list_application_ratings",
    summary="Compare teammate ratings with the AI",
    description=(
        f"{CAN_OPEN} An interviewer sees nobody's ratings and no AI levels until their "
        "own ratings are submitted."
    ),
    responses=ERRORS,
)
async def list_application_ratings(
    application_id: IdStr, context: CanOpen, session: DbSession
) -> ApiResponse[ApplicationRatings]:
    try:
        ratings = await service.list_ratings(session, context, application_id)
        return success(ReportMessage.RATINGS_FETCHED, ratings)
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/applications/{application_id}/notes",
    operation_id="list_application_notes",
    summary="List the team notes",
    description=f"{CAN_OPEN} Newest first. Candidates never see them.",
    responses=ERRORS,
)
async def list_application_notes(
    application_id: IdStr, context: CanOpen, session: DbSession, page: Page
) -> ApiResponse[PaginatedData[NoteRead]]:
    try:
        notes = await service.list_notes(session, context, application_id, page)
        return success(ReportMessage.NOTES_FETCHED, notes)
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/applications/{application_id}/decisions",
    operation_id="list_application_decisions",
    summary="List the decisions about a candidate",
    description=f"{CAN_READ} Newest first, with the reason and who decided.",
    responses=ERRORS,
)
async def list_application_decisions(
    application_id: IdStr, context: CanRead, session: DbSession, page: Page
) -> ApiResponse[PaginatedData[DecisionRead]]:
    try:
        decisions = await service.list_decisions(session, context, application_id, page)
        return success(ReportMessage.DECISIONS_FETCHED, decisions)
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/applications/{application_id}/history",
    operation_id="list_application_history",
    summary="Show what happened to a candidate",
    description=(
        f"{CAN_READ} Newest first, from the audit log: changes to the application and "
        "its tries, and who opened the answers."
    ),
    responses=ERRORS,
)
async def list_application_history(
    application_id: IdStr, context: CanRead, session: DbSession, page: Page
) -> ApiResponse[PaginatedData[HistoryItem]]:
    try:
        history = await service.list_history(session, context, application_id, page)
        return success(ReportMessage.HISTORY_FETCHED, history)
    except Exception as exc:
        raise_api_error(exc)


@router.put(
    "/applications/{application_id}/reviewed",
    operation_id="set_application_reviewed",
    summary="Mark a report as reviewed",
    description=(
        "Requires `candidates.update`. A label for the team that someone read the "
        "report. It is not a decision and never changes the stage."
    ),
    responses=ERRORS,
)
async def set_application_reviewed(
    application_id: IdStr,
    data: ReviewedUpdate,
    context: CanUpdate,
    session: DbSession,
) -> ApiResponse[ReviewedRead]:
    try:
        result = await service.set_reviewed(
            session, context, application_id, reviewed=data.reviewed
        )
        return success(
            ReportMessage.REVIEWED if data.reviewed else ReportMessage.REVIEW_REMOVED,
            result,
        )
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/applications/{application_id}/recommendation",
    status_code=status.HTTP_202_ACCEPTED,
    operation_id="request_recommendation",
    summary="Ask AI for its recommendation again",
    description=(
        "Requires `reports.create`. It also writes the text of the report. Marks that "
        "failed are made first. AI recommends by itself after the last round. Use this "
        "when `recommendation.is_outdated` is true, or to get one earlier. It replaces the "
        "old one and never changes the stage: a person decides. Follow the job with `GET "
        "/background-jobs/{job_id}`, then load the candidate again."
    ),
    responses={
        **ERRORS,
        **error_responses({409: "The candidate has not finished a round yet"}),
    },
)
async def request_recommendation(
    application_id: IdStr, context: CanCreate, session: DbSession
) -> ApiResponse[job_schemas.JobQueued]:
    try:
        job = await service.request_recommendation(session, context, application_id)
        return success(
            ReportMessage.RECOMMENDATION_STARTED,
            job_schemas.JobQueued(job_id=job.id, status=JobStatus(job.status)),
            status.HTTP_202_ACCEPTED,
        )
    except Exception as exc:
        raise_api_error(exc)
