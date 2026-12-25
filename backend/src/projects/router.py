from typing import Annotated

from fastapi import APIRouter, Depends, status

from src.auth.dependencies import (
    DbSession,
    require_any_permission,
    require_permission,
)
from src.auth.service import AuthContext
from src.candidate_portal.dependencies import CurrentCandidate
from src.exceptions import raise_api_error
from src.projects import service, utils
from src.projects.constants import ProjectKit, ProjectMessage, RunKind
from src.projects.schemas import KitList, ProjectRunRead
from src.schemas import ApiResponse, IdStr, error_responses, success

router = APIRouter(tags=["projects"])

CanUpdate = Annotated[AuthContext, Depends(require_permission("campaigns.update"))]
CanReview = Annotated[
    AuthContext, Depends(require_any_permission("candidates.read", "candidates.review"))
]

NOT_LOGGED_IN = "Not logged in, or the session has ended"
NO_PERMISSION = "No permission for this action"
NO_SESSION = "No candidate session, or it has ended. Open the personal link again"
WRONG_ORIGIN = "Wrong origin"
NOT_FOUND = "Not found for this candidate"
INVALID = "Validation failed"
RUN_CONFLICT = (
    "Not a project, already submitted, the time is over, nothing is saved, the last run is "
    "not finished, or all runs are used"
)
NOT_AVAILABLE = "Projects cannot run right now, or too many are open. Show the message"


@router.get(
    "/project-kits",
    operation_id="list_project_kits",
    summary="List the kits for a project",
    description=(
        "Requires `campaigns.update`. The choices for `content.project.kit` of a work "
        "task. A kit has everything installed, because a project has no internet."
    ),
    responses=error_responses({401: NOT_LOGGED_IN, 403: NO_PERMISSION}),
)
async def list_project_kits(_: CanUpdate) -> ApiResponse[KitList]:
    try:
        kits = KitList(
            items=[utils.read_kit(kit) for kit in ProjectKit], can_run=utils.can_run()
        )
        return success(ProjectMessage.KITS_FETCHED, kits)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/candidate/attempts/{attempt_id}/project/tests",
    status_code=status.HTTP_202_ACCEPTED,
    operation_id="test_project",
    summary="Run the visible tests of a project",
    description=(
        "Requires the candidate session. Save the files first with "
        "`PUT /candidate/attempts/{attempt_id}/work-task`: it tests what is saved. Then "
        "load `GET /candidate/attempts/{attempt_id}/project/runs/{run_id}` every second. "
        "The hidden tests run after submitting."
    ),
    responses=error_responses(
        {
            401: NO_SESSION,
            403: WRONG_ORIGIN,
            404: NOT_FOUND,
            409: RUN_CONFLICT,
            422: INVALID,
            503: NOT_AVAILABLE,
        }
    ),
)
async def test_project(
    attempt_id: IdStr, candidate: CurrentCandidate, session: DbSession
) -> ApiResponse[ProjectRunRead]:
    try:
        run = await service.start_run(session, candidate, attempt_id, RunKind.TEST)
        return success(ProjectMessage.STARTED, run, status.HTTP_202_ACCEPTED)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/candidate/attempts/{attempt_id}/project/preview",
    status_code=status.HTTP_202_ACCEPTED,
    operation_id="open_project_preview",
    summary="Open or update the live preview of a project",
    description=(
        "Requires the candidate session. Opens what is saved, and `url` can be shown in "
        "a frame beside the code. Call it again after a save: the open preview is updated "
        "and usually keeps its `url`. It closes 10 minutes after the last call. Follow it "
        "with `GET /candidate/attempts/{attempt_id}/project/runs/{run_id}`."
    ),
    responses=error_responses(
        {
            401: NO_SESSION,
            403: WRONG_ORIGIN,
            404: NOT_FOUND,
            409: RUN_CONFLICT,
            422: INVALID,
            503: NOT_AVAILABLE,
        }
    ),
)
async def open_project_preview(
    attempt_id: IdStr, candidate: CurrentCandidate, session: DbSession
) -> ApiResponse[ProjectRunRead]:
    try:
        run = await service.start_run(session, candidate, attempt_id, RunKind.PREVIEW)
        return success(ProjectMessage.STARTED, run, status.HTTP_202_ACCEPTED)
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/candidate/attempts/{attempt_id}/project/runs/{run_id}",
    operation_id="get_project_run",
    summary="Load a test run or a preview",
    description="Requires the candidate session. Load it until `status` is not "
    "`running`.",
    responses=error_responses({401: NO_SESSION, 404: NOT_FOUND, 422: INVALID}),
)
async def get_project_run(
    attempt_id: IdStr, run_id: IdStr, candidate: CurrentCandidate, session: DbSession
) -> ApiResponse[ProjectRunRead]:
    try:
        run = await service.read_run(session, candidate, attempt_id, run_id)
        return success(ProjectMessage.FETCHED, run)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/applications/{application_id}/attempts/{attempt_id}/project/preview",
    status_code=status.HTTP_202_ACCEPTED,
    operation_id="open_submitted_project",
    summary="Open the project that a candidate handed in",
    description=(
        "Requires `candidates.read`, or `candidates.review` for an assigned candidate. "
        "Only after submitting. The preview closes after 10 minutes. Follow it with `GET "
        "/applications/{application_id}/attempts/{attempt_id}/project/runs/{run_id}`."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: "Not found in your organisation",
            409: "Not submitted, no project was handed in, the last preview is still "
            "starting, or all runs are used",
            422: INVALID,
            503: NOT_AVAILABLE,
        }
    ),
)
async def open_submitted_project(
    application_id: IdStr, attempt_id: IdStr, context: CanReview, session: DbSession
) -> ApiResponse[ProjectRunRead]:
    try:
        run = await service.start_team_preview(
            session, context, application_id, attempt_id
        )
        return success(ProjectMessage.STARTED, run, status.HTTP_202_ACCEPTED)
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/applications/{application_id}/attempts/{attempt_id}/project/runs/{run_id}",
    operation_id="get_submitted_project_run",
    summary="Load the preview of a submitted project",
    description=(
        "Requires `candidates.read`, or `candidates.review` for an assigned candidate. "
        "Load it until `status` is not `running`."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: "Not found in your organisation",
            422: INVALID,
        }
    ),
)
async def get_submitted_project_run(
    application_id: IdStr,
    attempt_id: IdStr,
    run_id: IdStr,
    context: CanReview,
    session: DbSession,
) -> ApiResponse[ProjectRunRead]:
    try:
        run = await service.read_team_preview(
            session, context, application_id, attempt_id, run_id
        )
        return success(ProjectMessage.FETCHED, run)
    except Exception as exc:
        raise_api_error(exc)
