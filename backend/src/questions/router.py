from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from src.auth.dependencies import DbSession, require_permission
from src.auth.service import AuthContext
from src.exceptions import raise_api_error
from src.jobs.schemas import SetupJobId
from src.pagination import PaginatedData, PaginationParams, pagination_params
from src.questions import service
from src.questions.constants import QuestionMessage, QuestionType
from src.questions.schemas import (
    ApproveAllRequest,
    ApprovedQuestions,
    CampaignVersion,
    FromSavedRequest,
    InterviewQuestionChanged,
    InterviewQuestionCreate,
    InterviewQuestionUpdate,
    OrderRequest,
    QuestionsRead,
    SavedQuestionRead,
    SaveQuestionRequest,
    TestQuestionChanged,
    TestQuestionCreate,
    TestQuestionsChanged,
    TestQuestionUpdate,
)
from src.schemas import ApiResponse, EmptyData, IdStr, error_responses, success

router = APIRouter(tags=["questions"])

CanUpdate = Annotated[AuthContext, Depends(require_permission("campaigns.update"))]
Page = Annotated[PaginationParams, Depends(pagination_params)]

READ_ERRORS = {
    401: "Not logged in, or the session has ended",
    403: "No permission",
    404: "Not found in your organisation",
    422: "Validation failed",
}
CHANGE_ERRORS = {
    **READ_ERRORS,
    403: "No permission, or the request did not come from the frontend",
}
LOCKED = (
    "A campaign only has a copy: change the job itself. Or someone has started, or it is "
    "closed"
)
SETUP_ERRORS = {**CHANGE_ERRORS, 409: LOCKED}
ADD_ERRORS = {**CHANGE_ERRORS, 409: f"{LOCKED}, or it has too many questions"}
REMOVE_ERRORS = {
    **CHANGE_ERRORS,
    409: f"{LOCKED}, or it is the last question of a published step",
}


@router.get(
    "/campaigns/{campaign_id}/questions",
    operation_id="list_campaign_questions",
    summary="List the test and interview questions of a job",
    description=(
        "Requires `campaigns.update`. Includes drafts, correct options and expected "
        "answers, so never show it to a candidate."
    ),
    responses=error_responses(READ_ERRORS),
)
async def list_campaign_questions(
    campaign_id: IdStr,
    context: CanUpdate,
    session: DbSession,
    job_id: SetupJobId = None,
) -> ApiResponse[QuestionsRead]:
    try:
        questions = await service.get_questions(session, context, campaign_id, job_id)
        return success(QuestionMessage.FETCHED, questions)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/campaigns/{campaign_id}/test-questions",
    status_code=status.HTTP_201_CREATED,
    operation_id="add_test_question",
    summary="Write a test question",
    description=(
        "Requires `campaigns.update`. It is added at the end of the test of the job that "
        "`skill_id` belongs to, and approved at once. "
        "`choice` needs 2 to 6 different options and one correct option; `code` needs "
        "starter code for at least one language. Its code is not run: AI suggests the mark."
    ),
    responses=error_responses(ADD_ERRORS),
)
async def add_test_question(
    campaign_id: IdStr,
    data: TestQuestionCreate,
    context: CanUpdate,
    session: DbSession,
) -> ApiResponse[TestQuestionChanged]:
    try:
        result = await service.add_test_question(session, context, campaign_id, data)
        return success(QuestionMessage.ADDED, result, status.HTTP_201_CREATED)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/campaigns/{campaign_id}/test-questions/approve-all",
    operation_id="approve_test_questions",
    summary="Approve the drafts a person has read",
    description=(
        "Requires `campaigns.update`. Send the IDs that were on screen. Only those that "
        "are still drafts are approved; the rest are ignored."
    ),
    responses=error_responses(SETUP_ERRORS),
)
async def approve_test_questions(
    campaign_id: IdStr,
    data: ApproveAllRequest,
    context: CanUpdate,
    session: DbSession,
    job_id: SetupJobId = None,
) -> ApiResponse[ApprovedQuestions]:
    try:
        result = await service.approve_test_questions(
            session, context, campaign_id, job_id, list(data.ids)
        )
        return success(QuestionMessage.APPROVED_ALL, result)
    except Exception as exc:
        raise_api_error(exc)


@router.put(
    "/campaigns/{campaign_id}/test-questions/order",
    operation_id="order_test_questions",
    summary="Change the order of the test questions",
    description=(
        "Requires `campaigns.update`. Send every question ID of one test once, drafts too. If "
        "the list no longer matches, nothing changes: load the questions again."
    ),
    responses=error_responses(
        {**CHANGE_ERRORS, 409: f"{LOCKED}, or the list of questions has changed"}
    ),
)
async def order_test_questions(
    campaign_id: IdStr,
    data: OrderRequest,
    context: CanUpdate,
    session: DbSession,
    job_id: SetupJobId = None,
) -> ApiResponse[TestQuestionsChanged]:
    try:
        result = await service.order_test_questions(
            session, context, campaign_id, job_id, list(data.ids)
        )
        return success(QuestionMessage.ORDERED, result)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/campaigns/{campaign_id}/test-questions/from-saved",
    status_code=status.HTTP_201_CREATED,
    operation_id="add_saved_questions_to_campaign",
    summary="Add saved questions to the test",
    description=(
        "Requires `campaigns.update`. Copies are added at the end and approved at once. "
        "Each gets the skill of the job with the same name, or `skill_id` when there is "
        "none. Without either, nothing is added and the answer is 422."
    ),
    responses=error_responses(ADD_ERRORS),
)
async def add_saved_questions_to_campaign(
    campaign_id: IdStr,
    data: FromSavedRequest,
    context: CanUpdate,
    session: DbSession,
    job_id: SetupJobId = None,
) -> ApiResponse[TestQuestionsChanged]:
    try:
        result = await service.add_from_saved(
            session, context, campaign_id, job_id, data
        )
        return success(QuestionMessage.SAVED_ADDED, result, status.HTTP_201_CREATED)
    except Exception as exc:
        raise_api_error(exc)


@router.patch(
    "/test-questions/{question_id}",
    operation_id="update_test_question",
    summary="Edit a test question",
    description=(
        "Requires `campaigns.update`. Send only what changed. Saving also approves the "
        "question."
    ),
    responses=error_responses(SETUP_ERRORS),
)
async def update_test_question(
    question_id: IdStr,
    data: TestQuestionUpdate,
    context: CanUpdate,
    session: DbSession,
) -> ApiResponse[TestQuestionChanged]:
    try:
        result = await service.update_test_question(session, context, question_id, data)
        return success(QuestionMessage.UPDATED, result)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/test-questions/{question_id}/approve",
    operation_id="approve_test_question",
    summary="Approve a draft",
    description=(
        "Requires `campaigns.update`. Approving an approved question changes nothing."
    ),
    responses=error_responses(SETUP_ERRORS),
)
async def approve_test_question(
    question_id: IdStr, context: CanUpdate, session: DbSession
) -> ApiResponse[TestQuestionChanged]:
    try:
        result = await service.approve_test_question(session, context, question_id)
        return success(QuestionMessage.APPROVED, result)
    except Exception as exc:
        raise_api_error(exc)


@router.delete(
    "/test-questions/{question_id}",
    operation_id="remove_test_question",
    summary="Discard a draft or remove a test question",
    description=(
        "Requires `campaigns.update`. The last approved question of a published test "
        "cannot be removed."
    ),
    responses=error_responses(REMOVE_ERRORS),
)
async def remove_test_question(
    question_id: IdStr, context: CanUpdate, session: DbSession
) -> ApiResponse[CampaignVersion]:
    try:
        result = await service.remove_test_question(session, context, question_id)
        return success(QuestionMessage.REMOVED, result)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/campaigns/{campaign_id}/interview-questions",
    status_code=status.HTTP_201_CREATED,
    operation_id="add_interview_question",
    summary="Add an interview question",
    description=(
        "Requires `campaigns.update`. It is added to the job that `skill_id` belongs to. "
        "Interview questions have no approval of their "
        "own: approving the round approves them."
    ),
    responses=error_responses(ADD_ERRORS),
)
async def add_interview_question(
    campaign_id: IdStr,
    data: InterviewQuestionCreate,
    context: CanUpdate,
    session: DbSession,
) -> ApiResponse[InterviewQuestionChanged]:
    try:
        result = await service.add_interview_question(
            session, context, campaign_id, data
        )
        return success(QuestionMessage.ADDED, result, status.HTTP_201_CREATED)
    except Exception as exc:
        raise_api_error(exc)


@router.patch(
    "/interview-questions/{question_id}",
    operation_id="update_interview_question",
    summary="Edit an interview question",
    description="Requires `campaigns.update`. Send only what changed.",
    responses=error_responses(SETUP_ERRORS),
)
async def update_interview_question(
    question_id: IdStr,
    data: InterviewQuestionUpdate,
    context: CanUpdate,
    session: DbSession,
) -> ApiResponse[InterviewQuestionChanged]:
    try:
        result = await service.update_interview_question(
            session, context, question_id, data
        )
        return success(QuestionMessage.UPDATED, result)
    except Exception as exc:
        raise_api_error(exc)


@router.delete(
    "/interview-questions/{question_id}",
    operation_id="remove_interview_question",
    summary="Remove an interview question",
    description=(
        "Requires `campaigns.update`. An interview can be left without saved questions: "
        "in a voice interview AI writes its own."
    ),
    responses=error_responses(SETUP_ERRORS),
)
async def remove_interview_question(
    question_id: IdStr, context: CanUpdate, session: DbSession
) -> ApiResponse[CampaignVersion]:
    try:
        result = await service.remove_interview_question(session, context, question_id)
        return success(QuestionMessage.REMOVED, result)
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/saved-questions",
    operation_id="list_saved_questions",
    summary="Search the organisation's saved questions",
    description="Requires `campaigns.update`. Newest first.",
    responses=error_responses(
        {code: text for code, text in READ_ERRORS.items() if code != 404}
    ),
)
async def list_saved_questions(
    context: CanUpdate,
    session: DbSession,
    page: Page,
    search: Annotated[
        str | None,
        Query(max_length=200, description="Part of the question or skill name"),
    ] = None,
    question_type: Annotated[
        QuestionType | None, Query(alias="type", description="Only this type")
    ] = None,
) -> ApiResponse[PaginatedData[SavedQuestionRead]]:
    try:
        saved = await service.list_saved_questions(
            session, context, page, search=search, question_type=question_type
        )
        return success(QuestionMessage.SAVED_FETCHED, saved)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/saved-questions",
    status_code=status.HTTP_201_CREATED,
    operation_id="save_question",
    summary="Save a test question for later",
    description=(
        "Requires `campaigns.update`. Keeps a copy that later campaigns can add. Works "
        "for a locked campaign too. Saving the same question again updates the copy."
    ),
    responses=error_responses(CHANGE_ERRORS),
)
async def save_question(
    data: SaveQuestionRequest, context: CanUpdate, session: DbSession
) -> ApiResponse[SavedQuestionRead]:
    try:
        saved = await service.save_question(session, context, data.question_id)
        return success(QuestionMessage.SAVED, saved, status.HTTP_201_CREATED)
    except Exception as exc:
        raise_api_error(exc)


@router.delete(
    "/saved-questions/{saved_question_id}",
    operation_id="remove_saved_question",
    summary="Remove a saved question",
    description=(
        "Requires `campaigns.update`. Campaigns that already use it keep their copy."
    ),
    responses=error_responses(CHANGE_ERRORS),
)
async def remove_saved_question(
    saved_question_id: IdStr, context: CanUpdate, session: DbSession
) -> ApiResponse[EmptyData]:
    try:
        await service.remove_saved_question(session, context, saved_question_id)
        return success(QuestionMessage.SAVED_REMOVED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)
