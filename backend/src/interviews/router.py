from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from src.auth.dependencies import (
    DbSession,
    require_any_permission,
    require_permission,
)
from src.auth.service import AuthContext
from src.background_jobs import schemas as job_schemas
from src.background_jobs.constants import JobStatus
from src.candidate_portal.dependencies import CurrentCandidate
from src.exceptions import raise_api_error
from src.interviews import service
from src.interviews.constants import InterviewMessage
from src.interviews.schemas import (
    InterviewRead,
    RecordingAnswer,
    RecordingChoice,
    ResumeQuestions,
    ResumeQuestionUpdate,
    TurnAnswerRequest,
    TurnAnswerResult,
    WindowResult,
    WindowSaved,
    WindowUpdate,
)
from src.schemas import ApiResponse, IdStr, error_responses, success

router = APIRouter(tags=["candidate interview"])

CanReview = Annotated[
    AuthContext, Depends(require_any_permission("candidates.read", "candidates.review"))
]
CanUpdate = Annotated[AuthContext, Depends(require_permission("candidates.update"))]

NO_CANDIDATE = "No candidate session. Open the personal link again"
NOT_OWN_INTERVIEW = "Not an interview of this candidate"
NOT_LOGGED_IN = "Not logged in, or the session has ended"
NOT_FOUND = "Not found in your organisation, or not assigned to you"
INVALID = "Validation failed"


@router.get(
    "/candidate/attempts/{attempt_id}/interview",
    operation_id="get_candidate_interview",
    summary="Join the interview, or join again",
    description=(
        "Requires the candidate cookie. Returns the questions so far and the current "
        "one, so the interview continues where it stopped. It counts as contact: after "
        "a lost connection of up to 10 minutes the lost time is added to "
        "`deadline_at`, and after that the state becomes `needs_team`. The browser "
        "speaks the questions itself."
    ),
    responses=error_responses(
        {401: NO_CANDIDATE, 404: NOT_OWN_INTERVIEW, 422: INVALID}
    ),
)
async def get_candidate_interview(
    attempt_id: IdStr, candidate: CurrentCandidate, session: DbSession
) -> ApiResponse[InterviewRead]:
    try:
        interview = await service.get_interview(session, candidate, attempt_id)
        return success(InterviewMessage.FETCHED, interview)
    except Exception as exc:
        raise_api_error(exc)


@router.put(
    "/candidate/attempts/{attempt_id}/recording",
    operation_id="answer_recording_question",
    summary="Allow or refuse the recording of the call",
    description=(
        "Needs the candidate session. Send it before the voice call starts. Nothing is "
        "recorded without `allowed: true`. Saying no later stops the recording and deletes it "
        "within a few minutes."
    ),
    responses=error_responses(
        {
            401: NO_CANDIDATE,
            404: NOT_OWN_INTERVIEW,
            409: "The interview is finished, is never recorded, or the text has changed",
            422: INVALID,
        }
    ),
)
async def answer_recording_question(
    attempt_id: IdStr,
    data: RecordingAnswer,
    candidate: CurrentCandidate,
    session: DbSession,
) -> ApiResponse[RecordingChoice]:
    try:
        choice = await service.save_recording_choice(
            session, candidate, attempt_id, data
        )
        return success(InterviewMessage.RECORDING_SAVED, choice)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/candidate/attempts/{attempt_id}/turns/{turn_id}/answer",
    operation_id="answer_interview_turn",
    summary="Send an answer and get the next question",
    description=(
        "Requires the candidate cookie. Empty `text` skips the question. Sending the "
        "same `request_id` again adds nothing and returns the same next question, so "
        "it is safe to retry. After the deadline the current answer is still saved and "
        "the interview ends. `next` is null when it is over."
    ),
    responses=error_responses(
        {
            401: NO_CANDIDATE,
            403: "Wrong origin",
            404: "Not an interview or question of this candidate",
            409: (
                "The question is already answered, the interview is finished, it "
                "stopped and the company must decide, or the `request_id` was used "
                "for another question"
            ),
            422: INVALID,
        }
    ),
)
async def answer_interview_turn(
    attempt_id: IdStr,
    turn_id: IdStr,
    data: TurnAnswerRequest,
    candidate: CurrentCandidate,
    session: DbSession,
) -> ApiResponse[TurnAnswerResult]:
    try:
        result = await service.answer_turn(
            session, candidate, attempt_id, turn_id, data
        )
        return success(InterviewMessage.ANSWER_SAVED, result)
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/applications/{application_id}/interview-window",
    tags=["interview time"],
    operation_id="get_interview_window",
    summary="Get the interview time of a candidate",
    description=(
        "Requires `candidates.read`, or `candidates.review` for candidates of assigned "
        "campaigns. `window` is null when no time was offered yet."
    ),
    responses=error_responses(
        {401: NOT_LOGGED_IN, 403: "No permission", 404: NOT_FOUND, 422: INVALID}
    ),
)
async def get_interview_window(
    application_id: IdStr, context: CanReview, session: DbSession
) -> ApiResponse[WindowResult]:
    try:
        window = await service.read_window(session, context, application_id)
        return success(InterviewMessage.WINDOW_FETCHED, window)
    except Exception as exc:
        raise_api_error(exc)


@router.put(
    "/applications/{application_id}/interview-window",
    tags=["interview time"],
    operation_id="set_interview_window",
    summary="Offer an interview time",
    description=(
        "Requires `candidates.update`. Creates or replaces the time, clears the "
        "candidate's request for another one, and sends an email unless `notify` is "
        "false. Sending the same times twice sends one email. It does not change the "
        "stage or the `version` of the application."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: "No permission, or wrong origin",
            404: NOT_FOUND,
            409: (
                "Not in the interview stage, no AI interview for this candidate, "
                "already started or finished without a second try, the campaign is "
                "closed, or the person's data was deleted"
            ),
            422: INVALID,
        }
    ),
)
async def set_interview_window(
    application_id: IdStr,
    data: WindowUpdate,
    context: CanUpdate,
    session: DbSession,
) -> ApiResponse[WindowSaved]:
    try:
        saved = await service.offer_window(session, context, application_id, data)
        return success(InterviewMessage.WINDOW_SAVED, saved)
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/applications/{application_id}/resume-questions",
    tags=["resume questions"],
    operation_id="get_resume_questions",
    summary="Get the interview questions about a resume",
    description=(
        "Requires `candidates.update`. The questions that AI prepared for this person, on top "
        "of the must-ask questions that everyone gets. They need no approval, and can be "
        "changed or removed until the interview starts. AI prepares them when the interview "
        "time is set, or when a resume arrives after that. Includes expected points, so never "
        "show it to a candidate."
    ),
    responses=error_responses(
        {401: NOT_LOGGED_IN, 403: "No permission", 404: NOT_FOUND, 422: INVALID}
    ),
)
async def get_resume_questions(
    application_id: IdStr, context: CanUpdate, session: DbSession
) -> ApiResponse[ResumeQuestions]:
    try:
        result = await service.read_resume_questions(session, context, application_id)
        return success(InterviewMessage.QUESTIONS_FETCHED, result)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/applications/{application_id}/resume-questions/suggestions",
    status_code=status.HTTP_202_ACCEPTED,
    tags=["resume questions"],
    operation_id="suggest_resume_questions",
    summary="Prepare the questions about a resume again",
    description=(
        "Requires `candidates.update`. New questions replace the old ones. When a person "
        "changed one, the answer is 409 with `data.needs_confirmation`: ask, then send "
        "`replace_edits=true`. Follow the job with `GET /background-jobs/{job_id}`, then load "
        "the questions again."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: "No permission, or wrong origin",
            404: NOT_FOUND,
            409: (
                "The interview has started, it has no questions about the resume, there is no "
                "readable resume, or a person's changes would be lost"
            ),
            422: INVALID,
        }
    ),
)
async def suggest_resume_questions(
    application_id: IdStr,
    context: CanUpdate,
    session: DbSession,
    replace_edits: Annotated[
        bool, Query(description="True after the person agreed to lose their changes")
    ] = False,
) -> ApiResponse[job_schemas.JobQueued]:
    try:
        job = await service.request_resume_questions(
            session, context, application_id, replace_edits=replace_edits
        )
        return success(
            InterviewMessage.QUESTIONS_STARTED,
            job_schemas.JobQueued(job_id=job.id, status=JobStatus(job.status)),
            status.HTTP_202_ACCEPTED,
        )
    except Exception as exc:
        raise_api_error(exc)


@router.patch(
    "/applications/{application_id}/resume-questions/{question_id}",
    tags=["resume questions"],
    operation_id="update_resume_question",
    summary="Change a question about a resume",
    description=(
        "Requires `candidates.update`. Not possible once the interview has started. A question "
        "about something personal, such as age, family, religion or health, is refused with "
        "422."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: "No permission, or wrong origin",
            404: NOT_FOUND,
            409: "The interview has started",
            422: INVALID,
        }
    ),
)
async def update_resume_question(
    application_id: IdStr,
    question_id: IdStr,
    data: ResumeQuestionUpdate,
    context: CanUpdate,
    session: DbSession,
) -> ApiResponse[ResumeQuestions]:
    try:
        result = await service.update_resume_question(
            session, context, application_id, question_id, data
        )
        return success(InterviewMessage.QUESTION_SAVED, result)
    except Exception as exc:
        raise_api_error(exc)


@router.delete(
    "/applications/{application_id}/resume-questions/{question_id}",
    tags=["resume questions"],
    operation_id="remove_resume_question",
    summary="Remove a question about a resume",
    description=(
        "Requires `candidates.update`. Not possible once the interview has started. The "
        "must-ask questions are still asked."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: "No permission, or wrong origin",
            404: NOT_FOUND,
            409: "The interview has started",
            422: INVALID,
        }
    ),
)
async def remove_resume_question(
    application_id: IdStr,
    question_id: IdStr,
    context: CanUpdate,
    session: DbSession,
) -> ApiResponse[ResumeQuestions]:
    try:
        result = await service.remove_resume_question(
            session, context, application_id, question_id
        )
        return success(InterviewMessage.QUESTION_REMOVED, result)
    except Exception as exc:
        raise_api_error(exc)
