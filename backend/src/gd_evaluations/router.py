from typing import Annotated

from fastapi import APIRouter, Depends

from src.auth.dependencies import (
    DbSession,
    require_any_permission,
    require_permission,
)
from src.auth.service import AuthContext
from src.exceptions import raise_api_error
from src.gd_evaluations import service
from src.gd_evaluations.constants import Competency, DiscussionScoreMessage
from src.gd_evaluations.schemas import (
    CountingUpdate,
    DiscussionScoreRead,
    OverrideUpdate,
    RubricRead,
    ScoringStarted,
)
from src.schemas import ApiResponse, IdStr, error_responses, success

router = APIRouter(tags=["discussion scores"])

CanReadSetup = Annotated[
    AuthContext,
    Depends(require_any_permission("group_discussions.read", "campaigns.read")),
]
CanReview = Annotated[
    AuthContext, Depends(require_any_permission("candidates.read", "candidates.review"))
]
CanUpdate = Annotated[AuthContext, Depends(require_permission("candidates.update"))]

ERRORS = {
    401: "Not logged in, or the session has ended",
    403: "No permission",
    404: (
        "Not found in your organisation, not assigned to you, or an interview without "
        "a group discussion"
    ),
    422: "Validation failed",
}


@router.get(
    "/discussion-rubric",
    operation_id="get_discussion_rubric",
    summary="What a group discussion is scored on",
    description=(
        "Requires `group_discussions.read` or `campaigns.read`. The competencies with "
        "their standard weights, for the setup of a round. HR can change the weights "
        "for a round, but not the competencies."
    ),
    responses=error_responses({401: ERRORS[401], 403: ERRORS[403]}),
)
async def get_discussion_rubric(
    _: CanReadSetup, session: DbSession
) -> ApiResponse[RubricRead]:
    try:
        rubric = await service.read_rubric(session)
        return success(DiscussionScoreMessage.RUBRIC, rubric)
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/voice-interviews/{session_id}/discussion-evaluation",
    operation_id="get_discussion_evaluation",
    summary="Score of the group discussion, with everything for its report",
    description=(
        "Requires `candidates.read`, or `candidates.review` for assigned campaigns. "
        "Poll while `state` is `processing`. An interviewer sees the score after they "
        "rated the candidate. Evidence and moments hold the place in the recording; "
        "ask for a playback link only when someone presses play."
    ),
    responses=error_responses(ERRORS),
)
async def get_discussion_evaluation(
    session_id: IdStr, context: CanReview, session: DbSession
) -> ApiResponse[DiscussionScoreRead]:
    try:
        result = await service.read_score(session, context, session_id)
        return success(DiscussionScoreMessage.FETCHED, result)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/voice-interviews/{session_id}/discussion-evaluation",
    operation_id="request_discussion_evaluation",
    summary="Score the group discussion again",
    description=(
        "Requires `candidates.update`. Makes a new version and keeps the old one, but "
        "changes of people are not copied. Until it is ready, the round has no score. "
        "`data.reason` of a 409 is `not_ended`, `running` or `no_consent`."
    ),
    responses=error_responses({**ERRORS, 409: DiscussionScoreMessage.NOT_ENDED}),
    status_code=202,
)
async def request_discussion_evaluation(
    session_id: IdStr, context: CanUpdate, session: DbSession
) -> ApiResponse[ScoringStarted]:
    try:
        result = await service.score_again(session, context, session_id)
        return success(DiscussionScoreMessage.REQUESTED, result, 202)
    except Exception as exc:
        raise_api_error(exc)


@router.patch(
    "/voice-interviews/{session_id}/discussion-evaluation/competencies/{competency}",
    operation_id="override_discussion_competency",
    summary="Change the score of one competency",
    description=(
        "Requires `candidates.update` and a reason. The score of the AI stays visible, "
        "the overall score and the score of the round change at once, and the change is "
        "written to the audit log. `data.reason` of a 409 is `not_ready` or "
        "`nothing_changed`."
    ),
    responses=error_responses({**ERRORS, 409: DiscussionScoreMessage.NOT_READY}),
)
async def override_discussion_competency(
    session_id: IdStr,
    competency: Competency,
    data: OverrideUpdate,
    context: CanUpdate,
    session: DbSession,
) -> ApiResponse[DiscussionScoreRead]:
    try:
        result = await service.override_competency(
            session, context, session_id, competency, data
        )
        return success(DiscussionScoreMessage.OVERRIDDEN, result)
    except Exception as exc:
        raise_api_error(exc)


@router.patch(
    "/voice-interviews/{session_id}/discussion-evaluation/counting",
    operation_id="change_discussion_counting",
    summary="Count the discussion in the round, or leave it out",
    description=(
        "Requires `candidates.update` and a reason. Left out, the interview alone makes "
        "the score of the round. Also the way out when scoring failed."
    ),
    responses=error_responses({**ERRORS, 409: DiscussionScoreMessage.NOT_READY}),
)
async def change_discussion_counting(
    session_id: IdStr, data: CountingUpdate, context: CanUpdate, session: DbSession
) -> ApiResponse[DiscussionScoreRead]:
    try:
        result = await service.change_counting(session, context, session_id, data)
        return success(DiscussionScoreMessage.COUNTING_CHANGED, result)
    except Exception as exc:
        raise_api_error(exc)
