from typing import Annotated

from fastapi import APIRouter, Depends, status

from src.auth.dependencies import (
    DbSession,
    require_any_permission,
    require_permission,
)
from src.auth.service import AuthContext
from src.exceptions import raise_api_error
from src.reviews import service
from src.reviews.constants import ReviewMessage
from src.reviews.schemas import (
    AttemptResult,
    BulkDecisionRequest,
    BulkDecisionResult,
    DecisionRequest,
    DecisionResult,
    LeaveOutRequest,
    LeaveOutResult,
    MarkChangeRequest,
    MarkChangeResult,
    NoteRequest,
    NoteResult,
    RatingsRequest,
    RatingsResult,
    SecondTryRequest,
    SecondTryResult,
    WarningReviewRequest,
    WarningReviewResult,
)
from src.schemas import ApiResponse, EmptyData, IdStr, error_responses, success

router = APIRouter(tags=["reviews"])

CanDecide = Annotated[AuthContext, Depends(require_permission("reports.decide"))]
CanUpdate = Annotated[AuthContext, Depends(require_permission("candidates.update"))]
CanReview = Annotated[
    AuthContext, Depends(require_any_permission("candidates.read", "candidates.review"))
]

NOT_LOGGED_IN = "Not logged in, or the session has ended"
NO_PERMISSION = "No permission, or wrong origin"
NOT_FOUND = "Not found in your organisation, or not assigned to you"
INVALID = "Validation failed"
REVIEW_ACCESS = (
    "Requires `candidates.read` or `candidates.review`. With only "
    "`candidates.review`, works for candidates of assigned campaigns."
)


@router.post(
    "/applications/{application_id}/decisions",
    status_code=status.HTTP_201_CREATED,
    operation_id="decide_application",
    summary="Move forward, hold, end hold, select or reject",
    description=(
        "Requires `reports.decide`. The only way to change a stage. `move_forward` "
        "opens the next step that is not finished and not left out; the interview "
        "needs `window`, at least as long as the round with the candidate's extra time. "
        "Every outcome except `hold` ends a hold. The candidate gets "
        "an email, except for `hold` and `end_hold`, and never sees the reason. If the "
        "409 has `data.needs_confirmation`, show `data.unchecked_warnings` and "
        "`data.score_status`, then send again with `confirm: true`. If it has "
        "`data.version`, someone else was first: load the candidate again."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: (
                "Old version, already decided, confirmation needed, a step is still "
                "running, no step left, campaign closed (moving forward), or data "
                "deleted"
            ),
            422: (
                "Validation failed, or `window` is missing for the interview. "
                "`body.window.ends_at` when the slot is shorter than the round"
            ),
        }
    ),
)
async def decide_application(
    application_id: IdStr, data: DecisionRequest, context: CanDecide, session: DbSession
) -> ApiResponse[DecisionResult]:
    try:
        result = await service.decide(session, context, application_id, data)
        return success(ReviewMessage.DECIDED, result, status.HTTP_201_CREATED)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/campaigns/{campaign_id}/applications/bulk",
    operation_id="decide_applications_in_bulk",
    summary="Move forward, hold or reject several people",
    description=(
        "Requires `reports.decide`. Each person is handled separately, so some can "
        "succeed while others do not: always read `data.items`. `move_forward` works "
        "only when all selected people wait for the same next step; otherwise nobody "
        "is moved. `window` must be long enough for everyone selected, also with extra "
        "time; otherwise nobody is moved. Uses each person's current version."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: "Moving forward: different next steps, or the campaign is closed",
            422: (
                "Validation failed, or `window` is missing for the interview. "
                "`body.window.ends_at` when the slot is shorter than the round"
            ),
        }
    ),
)
async def decide_applications_in_bulk(
    campaign_id: IdStr,
    data: BulkDecisionRequest,
    context: CanDecide,
    session: DbSession,
) -> ApiResponse[BulkDecisionResult]:
    try:
        result = await service.decide_in_bulk(session, context, campaign_id, data)
        return success(ReviewMessage.BULK_DONE, result)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/applications/{application_id}/ratings",
    status_code=status.HTTP_201_CREATED,
    operation_id="rate_application",
    summary="Submit your ratings",
    description=(
        f"{REVIEW_ACCESS} Everybody must also be assigned to the campaign. Send one "
        "rating for each skill. Ratings are final. Possible after the candidate "
        "finished at least one step. An interviewer sees the marks afterwards."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: "No permission, not assigned to this campaign, or wrong origin",
            404: NOT_FOUND,
            409: "Already rated, no finished step, or the data was deleted",
            422: "Validation failed, or not exactly one rating for each skill",
        }
    ),
)
async def rate_application(
    application_id: IdStr, data: RatingsRequest, context: CanReview, session: DbSession
) -> ApiResponse[RatingsResult]:
    try:
        result = await service.add_ratings(
            session, context, application_id, data.ratings
        )
        return success(ReviewMessage.RATED, result, status.HTTP_201_CREATED)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/applications/{application_id}/notes",
    status_code=status.HTTP_201_CREATED,
    operation_id="add_application_note",
    summary="Add a team note",
    description=f"{REVIEW_ACCESS} The candidate never sees it.",
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: "The candidate's data was deleted",
            422: INVALID,
        }
    ),
)
async def add_application_note(
    application_id: IdStr, data: NoteRequest, context: CanReview, session: DbSession
) -> ApiResponse[NoteResult]:
    try:
        note = await service.add_note(session, context, application_id, data.body)
        return success(ReviewMessage.NOTE_ADDED, note, status.HTTP_201_CREATED)
    except Exception as exc:
        raise_api_error(exc)


@router.delete(
    "/notes/{note_id}",
    operation_id="delete_application_note",
    summary="Delete your own note",
    description=f"{REVIEW_ACCESS} Someone else's note gives 404.",
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: "Not found, or not your note",
            422: INVALID,
        }
    ),
)
async def delete_application_note(
    note_id: IdStr, context: CanReview, session: DbSession
) -> ApiResponse[EmptyData]:
    try:
        await service.delete_note(session, context, note_id)
        return success(ReviewMessage.NOTE_DELETED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/warnings/{warning_id}/review",
    operation_id="review_warning",
    summary="Review a warning",
    description=(
        f"{REVIEW_ACCESS} `concern` needs a note. Can be changed later. Never changes "
        "a mark or a stage."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: "The candidate's data was deleted",
            422: "Validation failed, or the note is missing for `concern`",
        }
    ),
)
async def review_warning(
    warning_id: IdStr,
    data: WarningReviewRequest,
    context: CanReview,
    session: DbSession,
) -> ApiResponse[WarningReviewResult]:
    try:
        result = await service.review_warning(session, context, warning_id, data)
        return success(ReviewMessage.WARNING_REVIEWED, result)
    except Exception as exc:
        raise_api_error(exc)


@router.patch(
    "/marks/{mark_id}",
    operation_id="change_mark",
    summary="Change or add a mark",
    description=(
        "Requires `candidates.update`. The first value stays in `first_score`. Scores "
        "are calculated when read, so load the candidate again afterwards."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: "Already selected or rejected, or the data was deleted",
            422: INVALID,
        }
    ),
)
async def change_mark(
    mark_id: IdStr, data: MarkChangeRequest, context: CanUpdate, session: DbSession
) -> ApiResponse[MarkChangeResult]:
    try:
        result = await service.change_mark(session, context, mark_id, data)
        return success(ReviewMessage.MARK_CHANGED, result)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/applications/{application_id}/leave-out",
    status_code=status.HTTP_201_CREATED,
    operation_id="leave_step_out",
    summary="Leave a step out for one candidate",
    description=(
        "Requires `candidates.update`. The step no longer counts in the score. The "
        "stage does not change: decide next. A session that waits for the team is "
        "ended. Sends no message."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: (
                "Already left out, finished, running now, the last step that counts, "
                "already decided, or data deleted"
            ),
            422: INVALID,
        }
    ),
)
async def leave_step_out(
    application_id: IdStr, data: LeaveOutRequest, context: CanUpdate, session: DbSession
) -> ApiResponse[LeaveOutResult]:
    try:
        result = await service.leave_step_out(session, context, application_id, data)
        return success(ReviewMessage.STEP_LEFT_OUT, result, status.HTTP_201_CREATED)
    except Exception as exc:
        raise_api_error(exc)


@router.delete(
    "/applications/{application_id}/leave-out/{step_id}",
    operation_id="put_step_back",
    summary="Count a left out step again",
    description=(
        "Requires `candidates.update`. Possible until the candidate is selected or "
        "rejected."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: "Not found, or the step is not left out",
            409: "Already selected or rejected, or the data was deleted",
            422: INVALID,
        }
    ),
)
async def put_step_back(
    application_id: IdStr, step_id: IdStr, context: CanUpdate, session: DbSession
) -> ApiResponse[LeaveOutResult]:
    try:
        result = await service.put_step_back(session, context, application_id, step_id)
        return success(ReviewMessage.STEP_PUT_BACK, result)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/applications/{application_id}/second-try",
    status_code=status.HTTP_201_CREATED,
    operation_id="offer_second_try",
    summary="Offer a second try, or a new time after a lost connection",
    description=(
        "Requires `candidates.update`. The latest try must be finished or in "
        "`needs_team`; a stopped one is ended first. The step can be an earlier one "
        "than the current stage. The interview needs `window`, at least as long as the "
        "round with the candidate's extra time. The candidate gets an "
        "email. The latest finished try counts, and earlier ones stay visible."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: (
                "Not started or still running, left out, a second try is already "
                "open, campaign closed, already decided, or data deleted"
            ),
            422: (
                "Validation failed, or `window` is missing for the interview. "
                "`body.window.ends_at` when the slot is shorter than the round"
            ),
        }
    ),
)
async def offer_second_try(
    application_id: IdStr,
    data: SecondTryRequest,
    context: CanUpdate,
    session: DbSession,
) -> ApiResponse[SecondTryResult]:
    try:
        result = await service.offer_second_try(session, context, application_id, data)
        return success(
            ReviewMessage.SECOND_TRY_OFFERED, result, status.HTTP_201_CREATED
        )
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/attempts/{attempt_id}/continue",
    operation_id="continue_attempt",
    summary="Let a candidate continue a stopped session",
    description=(
        "Requires `candidates.update`. Only for an attempt in `needs_team`. The "
        "clock stays paused until the candidate is back, for up to 24 hours, and then "
        "at least 5 minutes are left. Emails "
        "a new personal link. Works in every campaign status."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: "Not waiting for the team, already decided, or data deleted",
            422: INVALID,
        }
    ),
)
async def continue_attempt(
    attempt_id: IdStr, context: CanUpdate, session: DbSession
) -> ApiResponse[AttemptResult]:
    try:
        result = await service.continue_attempt(session, context, attempt_id)
        return success(ReviewMessage.ATTEMPT_CONTINUED, result)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/attempts/{attempt_id}/end",
    operation_id="end_attempt",
    summary="End a stopped session",
    description=(
        "Requires `candidates.update`. Only for an attempt in `needs_team`. The "
        "answers given count, and marking starts in the background."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: "Not waiting for the team, already decided, or data deleted",
            422: INVALID,
        }
    ),
)
async def end_attempt(
    attempt_id: IdStr, context: CanUpdate, session: DbSession
) -> ApiResponse[AttemptResult]:
    try:
        result = await service.end_attempt(session, context, attempt_id)
        return success(ReviewMessage.ATTEMPT_ENDED, result)
    except Exception as exc:
        raise_api_error(exc)
