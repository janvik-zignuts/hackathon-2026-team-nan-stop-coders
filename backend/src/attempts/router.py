from datetime import UTC, datetime

from fastapi import APIRouter, Response, status

from src.attempts import service
from src.attempts.constants import AttemptMessage, AttemptMode, AttemptState
from src.attempts.schemas import (
    AnswerSave,
    AnswerSaved,
    AttemptRead,
    AttemptStart,
    AttemptSummary,
    ContactRead,
    ExplanationsCreate,
    ModeUpdate,
    NoticeAccept,
    OwnWarning,
    OwnWarnings,
    RunRead,
    RunRequest,
    StepNotice,
    SubmitRead,
    WarningsCreate,
    WarningsSaved,
)
from src.auth.dependencies import DbSession
from src.campaigns.constants import StepKind
from src.candidate_portal.dependencies import CurrentCandidate
from src.exceptions import raise_api_error
from src.interviews import service as interview_service
from src.schemas import ApiResponse, IdStr, error_responses, success

router = APIRouter(prefix="/candidate", tags=["candidate steps"])

NO_SESSION = "No candidate session, or it has ended. Open the personal link again"
WRONG_ORIGIN = "Wrong origin"
NOT_FOUND = "Not found for this candidate"
VALIDATION = "Validation failed"
NOT_RUNNING = "The time is over, the test is finished, or this is not a test"


@router.get(
    "/steps/{step_id}/notice",
    operation_id="get_step_notice",
    summary="Read the notice of a step",
    description="Requires the candidate session. Show it before every step.",
    responses=error_responses({401: NO_SESSION, 404: NOT_FOUND, 422: VALIDATION}),
)
async def get_step_notice(
    step_id: IdStr, candidate: CurrentCandidate, session: DbSession
) -> ApiResponse[StepNotice]:
    try:
        notice = await service.get_notice(session, candidate, step_id)
        return success(AttemptMessage.NOTICE_FETCHED, notice)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/steps/{step_id}/notice",
    operation_id="accept_step_notice",
    summary="Accept the notice of a step",
    description=(
        "Requires the candidate session. Send the `version` that was read. Accepting "
        "twice changes nothing."
    ),
    responses=error_responses(
        {
            401: NO_SESSION,
            403: WRONG_ORIGIN,
            404: NOT_FOUND,
            409: "The notice has changed. Load it again",
            422: VALIDATION,
        }
    ),
)
async def accept_step_notice(
    step_id: IdStr, body: NoticeAccept, candidate: CurrentCandidate, session: DbSession
) -> ApiResponse[StepNotice]:
    try:
        notice = await service.accept_notice(session, candidate, step_id, body.version)
        return success(AttemptMessage.NOTICE_ACCEPTED, notice)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/steps/{step_id}/attempts",
    status_code=status.HTTP_201_CREATED,
    operation_id="start_attempt",
    summary="Start a step, or continue it",
    description=(
        "Requires the candidate session. Returns 201 for a new attempt and 200 for the "
        "one that is already running, also after a refresh. If the time of a running "
        "test is over, it is submitted and returned with the state `submitted`. Load "
        "the questions next, with `GET /candidate/attempts/{attempt_id}` for a test and "
        "`GET /candidate/attempts/{attempt_id}/interview` for an interview."
    ),
    responses={
        200: {
            "model": ApiResponse[AttemptSummary],
            "description": "The step was already started",
        },
        **error_responses(
            {
                401: NO_SESSION,
                403: WRONG_ORIGIN,
                404: NOT_FOUND,
                409: "Cannot start now. `data.reason` is `campaign_not_active`, "
                "`step_not_available`, `data_notice_needed`, "
                "`monitoring_notice_needed`, `interview_not_open`, "
                "`interview_limit_reached` or `already_finished`",
                422: VALIDATION,
            }
        ),
    },
)
async def start_attempt(
    step_id: IdStr,
    body: AttemptStart,
    candidate: CurrentCandidate,
    session: DbSession,
    response: Response,
) -> ApiResponse[AttemptSummary]:
    try:
        attempt, step, is_new = await service.start_attempt(
            session, candidate, step_id, body.mode
        )
        if is_new and step.kind == StepKind.INTERVIEW:
            await interview_service.start_interview(session, candidate, attempt)
        # One commit, so an interview never exists without its first question
        await session.commit()
        status_code = status.HTTP_201_CREATED if is_new else status.HTTP_200_OK
        response.status_code = status_code
        return success(
            AttemptMessage.STARTED if is_new else AttemptMessage.CONTINUED,
            service.build_summary(candidate, attempt, step),
            status_code,
        )
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/attempts/{attempt_id}",
    operation_id="get_attempt",
    summary="Open a step",
    description=(
        "Requires the candidate session. A running test comes with its questions and "
        "saved answers, never with keys or hidden tests. If the time is over, the test "
        "is submitted first. A finished test has no questions or answers."
    ),
    responses=error_responses({401: NO_SESSION, 404: NOT_FOUND, 422: VALIDATION}),
)
async def get_attempt(
    attempt_id: IdStr, candidate: CurrentCandidate, session: DbSession
) -> ApiResponse[AttemptRead]:
    try:
        attempt = await service.read_attempt(session, candidate, attempt_id)
        return success(AttemptMessage.FETCHED, attempt)
    except Exception as exc:
        raise_api_error(exc)


@router.put(
    "/attempts/{attempt_id}/answers/{question_id}",
    operation_id="save_answer",
    summary="Save one test answer",
    description=(
        "Requires the candidate session. Replaces the earlier answer. Send "
        '`{"option": 1}` for `choice`, `{"text": "..."}` for `written` and `case`, and '
        '`{"language": "python", "code": "..."}` for `code`. Answers are accepted up to '
        "5 seconds after the deadline. Send the saves of one question one after "
        "another, because the last one to arrive wins."
    ),
    responses=error_responses(
        {
            401: NO_SESSION,
            403: WRONG_ORIGIN,
            404: NOT_FOUND,
            409: NOT_RUNNING,
            422: "Validation failed, or the answer does not fit the question",
        }
    ),
)
async def save_answer(
    attempt_id: IdStr,
    question_id: IdStr,
    body: AnswerSave,
    candidate: CurrentCandidate,
    session: DbSession,
) -> ApiResponse[AnswerSaved]:
    try:
        saved_at = await service.save_answer(
            session, candidate, attempt_id, question_id, body.root
        )
        return success(
            AttemptMessage.ANSWER_SAVED,
            AnswerSaved(question_id=question_id, saved_at=saved_at),
        )
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/attempts/{attempt_id}/run",
    operation_id="run_code",
    summary="Ask to run the sample tests",
    description=(
        "Requires the candidate session. There is no safe place to run code yet, so "
        "`available` is always false and nothing is run or saved. Show the message, and "
        "save the code with the answer API."
    ),
    responses=error_responses(
        {
            401: NO_SESSION,
            403: WRONG_ORIGIN,
            404: NOT_FOUND,
            409: NOT_RUNNING,
            422: "Validation failed, or not a code question",
        }
    ),
)
async def run_code(
    attempt_id: IdStr, body: RunRequest, candidate: CurrentCandidate, session: DbSession
) -> ApiResponse[RunRead]:
    try:
        result = await service.run_code(session, candidate, attempt_id, body)
        return success(AttemptMessage.RUN_CHECKED, result)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/attempts/{attempt_id}/warnings",
    operation_id="add_attempt_warnings",
    summary="Send warnings",
    description=(
        "Requires the candidate session. Up to 50 at a time, and 500 are kept for one "
        "attempt. Sending the same `client_id` again is safe. A warning never stops the "
        "step or changes a mark. Send waiting warnings before submitting."
    ),
    responses=error_responses(
        {
            401: NO_SESSION,
            403: WRONG_ORIGIN,
            404: NOT_FOUND,
            409: "The step is already finished",
            422: "Validation failed, or a camera warning while camera checks are off",
        }
    ),
)
async def add_attempt_warnings(
    attempt_id: IdStr,
    body: WarningsCreate,
    candidate: CurrentCandidate,
    session: DbSession,
) -> ApiResponse[WarningsSaved]:
    try:
        saved = await service.add_warnings(session, candidate, attempt_id, body.items)
        return success(AttemptMessage.WARNINGS_SAVED, WarningsSaved(saved=saved))
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/attempts/{attempt_id}/warnings",
    operation_id="list_own_attempt_warnings",
    summary="List own warnings",
    description=(
        "Requires the candidate session. For the explanation screen. The team's review "
        "is never included."
    ),
    responses=error_responses({401: NO_SESSION, 404: NOT_FOUND, 422: VALIDATION}),
)
async def list_own_attempt_warnings(
    attempt_id: IdStr, candidate: CurrentCandidate, session: DbSession
) -> ApiResponse[OwnWarnings]:
    try:
        attempt, warnings = await service.list_own_warnings(
            session, candidate, attempt_id
        )
        return success(
            AttemptMessage.WARNINGS_FETCHED,
            OwnWarnings(
                items=[OwnWarning.model_validate(warning) for warning in warnings],
                warnings_explained=attempt.warnings_explained,
            ),
        )
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/attempts/{attempt_id}/heartbeat",
    operation_id="send_attempt_heartbeat",
    summary="Say that the candidate is still connected",
    description=(
        "Requires the candidate session. Send it every 10 seconds in an interview. "
        "After 20 seconds without contact the interview is paused. Back within 10 "
        "minutes, the lost time is added to `deadline_at`; later, the state is "
        "`needs_team`. In a test it only returns the state and the time: that clock "
        "never pauses."
    ),
    responses=error_responses(
        {401: NO_SESSION, 403: WRONG_ORIGIN, 404: NOT_FOUND, 422: VALIDATION}
    ),
)
async def send_attempt_heartbeat(
    attempt_id: IdStr, candidate: CurrentCandidate, session: DbSession
) -> ApiResponse[ContactRead]:
    try:
        attempt = await service.save_contact(session, candidate, attempt_id)
        return success(
            AttemptMessage.CONTACT_SAVED,
            ContactRead(
                state=AttemptState(attempt.state),
                server_now=datetime.now(UTC),
                deadline_at=attempt.deadline_at,
            ),
        )
    except Exception as exc:
        raise_api_error(exc)


@router.patch(
    "/attempts/{attempt_id}/mode",
    operation_id="change_attempt_mode",
    summary="Switch between voice and text",
    description=(
        "Requires the candidate session. Switching never affects the score. Voice is "
        "refused in a test and for a person with approved text only. After a switch to "
        "text, load the interview again: it continues with the next question."
    ),
    responses=error_responses(
        {
            401: NO_SESSION,
            403: WRONG_ORIGIN,
            404: NOT_FOUND,
            409: "The step is already finished, or voice is not available",
            422: VALIDATION,
        }
    ),
)
async def change_attempt_mode(
    attempt_id: IdStr, body: ModeUpdate, candidate: CurrentCandidate, session: DbSession
) -> ApiResponse[AttemptSummary]:
    try:
        attempt, step = await service.change_mode(
            session, candidate, attempt_id, body.mode
        )
        if body.mode == AttemptMode.TEXT and step.kind == StepKind.INTERVIEW:
            await interview_service.continue_in_text(session, candidate, attempt_id)
        return success(
            AttemptMessage.MODE_CHANGED,
            service.build_summary(candidate, attempt, step),
        )
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/attempts/{attempt_id}/submit",
    operation_id="submit_attempt",
    summary="Finish a step",
    description=(
        "Requires the candidate session. For a test and to end an interview. Submitting "
        "again returns the same result. Save the last answer and send waiting warnings "
        "first."
    ),
    responses=error_responses(
        {
            401: NO_SESSION,
            403: WRONG_ORIGIN,
            404: NOT_FOUND,
            409: "The interview was stopped, and the team decides what happens",
            422: VALIDATION,
        }
    ),
)
async def submit_attempt(
    attempt_id: IdStr, candidate: CurrentCandidate, session: DbSession
) -> ApiResponse[SubmitRead]:
    try:
        result = await service.submit_attempt(session, candidate, attempt_id)
        return success(AttemptMessage.SUBMITTED, result)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/attempts/{attempt_id}/explanations",
    operation_id="add_warning_explanations",
    summary="Explain warnings",
    description=(
        "Requires the candidate session. Optional, after submitting, up to 300 "
        "characters for each warning. An explanation cannot be changed. An empty list "
        "skips it."
    ),
    responses=error_responses(
        {
            401: NO_SESSION,
            403: WRONG_ORIGIN,
            404: "The attempt or a warning was not found for this candidate",
            409: "The step is not finished, a warning is already explained, or "
            "explanations are closed",
            422: VALIDATION,
        }
    ),
)
async def add_warning_explanations(
    attempt_id: IdStr,
    body: ExplanationsCreate,
    candidate: CurrentCandidate,
    session: DbSession,
) -> ApiResponse[OwnWarnings]:
    try:
        attempt, warnings = await service.add_explanations(
            session, candidate, attempt_id, body.items
        )
        return success(
            AttemptMessage.EXPLANATIONS_SAVED,
            OwnWarnings(
                items=[OwnWarning.model_validate(warning) for warning in warnings],
                warnings_explained=attempt.warnings_explained,
            ),
        )
    except Exception as exc:
        raise_api_error(exc)
