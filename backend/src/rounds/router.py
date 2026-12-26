from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from src.auth.dependencies import DbSession, require_permission
from src.auth.service import AuthContext
from src.background_jobs import schemas as job_schemas
from src.background_jobs.constants import JobStatus
from src.background_jobs.models import BackgroundJob
from src.exceptions import raise_api_error
from src.jobs.schemas import SetupJobId
from src.rounds import service
from src.rounds.constants import MAX_CODE_PROBLEMS, RoundMessage
from src.rounds.schemas import (
    InterviewSetupUpdate,
    JobRounds,
    JobsQueued,
    RoundContentUpdate,
    RoundRequestCreate,
    RoundRequestRead,
    VersionRequest,
)
from src.schemas import ApiResponse, IdStr, error_responses, success

router = APIRouter(tags=["rounds"])

CanUpdate = Annotated[AuthContext, Depends(require_permission("campaigns.update"))]
ReplaceEdits = Annotated[
    bool, Query(description="True after the person agreed to lose their changes")
]

NOT_LOGGED_IN = "Not logged in, or the session has ended"
NO_PERMISSION = "No permission for this action"
NOT_FOUND = "Not found in your organisation"
INVALID = "Validation failed. `data.errors` lists each `field` and `error`"
CONFLICT = (
    "The round is in a campaign, which only has a copy: change the job itself. Or someone else saved first, the job is finalised, the campaign is closed, or someone "
    "applied or was invited"
)
AI_CONFLICT = (
    "The part before it is not approved yet, a person's changes would be lost "
    "(`data.needs_confirmation`), the job is finalised, or people can already apply"
)
FOLLOW = (
    "Follow each job with `GET /background-jobs/{job_id}`, then load the rounds again."
)


def _queued(job: BackgroundJob) -> job_schemas.JobQueued:
    return job_schemas.JobQueued(job_id=job.id, status=JobStatus(job.status))


@router.get(
    "/campaigns/{campaign_id}/rounds",
    operation_id="list_job_rounds",
    summary="Get the rounds of a job",
    description=(
        "Requires `campaigns.update`. Everything for the screens of one job: its rounds with "
        "their content, what each one still needs, what blocks finalising and publishing, and "
        "the AI requests that are running. Includes correct options and characters, so never "
        "show it to a candidate."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            422: INVALID,
        }
    ),
)
async def list_job_rounds(
    campaign_id: IdStr,
    context: CanUpdate,
    session: DbSession,
    job_id: SetupJobId = None,
) -> ApiResponse[JobRounds]:
    try:
        result = await service.read_rounds(session, context, campaign_id, job_id)
        return success(RoundMessage.FETCHED, result)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/campaigns/{campaign_id}/rounds/suggestions",
    status_code=status.HTTP_202_ACCEPTED,
    operation_id="suggest_job_rounds",
    summary="Get rounds from AI",
    description=(
        "Requires `campaigns.update`. Approve the skills first. AI chooses 2 to 4 rounds from "
        "the fixed kinds, with a name, reason, skills, topics, minutes and share for each. It "
        "replaces the rounds of the job and their content. When a person changed them, the "
        "answer is 409 with `data.needs_confirmation`: ask, then send `replace_edits=true`. "
        f"Nothing is approved by it. {FOLLOW}"
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: AI_CONFLICT,
            422: INVALID,
        }
    ),
)
async def suggest_job_rounds(
    campaign_id: IdStr,
    context: CanUpdate,
    session: DbSession,
    job_id: SetupJobId = None,
    replace_edits: ReplaceEdits = False,
) -> ApiResponse[job_schemas.JobQueued]:
    try:
        result = await service.request_plan(
            session, context, campaign_id, job_id, replace_edits=replace_edits
        )
        return success(
            RoundMessage.PLAN_STARTED, _queued(result), status.HTTP_202_ACCEPTED
        )
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/campaigns/{campaign_id}/rounds/content/suggestions",
    status_code=status.HTTP_202_ACCEPTED,
    operation_id="suggest_all_round_content",
    summary="Get the content of every empty round from AI",
    description=(
        "Requires `campaigns.update`. Approve the rounds first (`POST "
        "/campaigns/{campaign_id}/approvals/steps`). Starts one background job for each round "
        "without content, except interviews, which need none. "
        "Rounds that have content are not changed. A round with `submit_as` `project` is left "
        "out while projects are not available, and the answer is 409 when no other round is "
        f"left. {FOLLOW}"
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: AI_CONFLICT,
            422: INVALID,
        }
    ),
)
async def suggest_all_round_content(
    campaign_id: IdStr,
    context: CanUpdate,
    session: DbSession,
    job_id: SetupJobId = None,
) -> ApiResponse[JobsQueued]:
    try:
        result = await service.request_all_content(
            session, context, campaign_id, job_id
        )
        return success(
            RoundMessage.CONTENT_STARTED,
            JobsQueued(items=[_queued(job) for job in result]),
            status.HTTP_202_ACCEPTED,
        )
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/campaigns/{campaign_id}/round-requests",
    status_code=status.HTTP_202_ACCEPTED,
    operation_id="request_round",
    summary="Ask for a round in your own words",
    description=(
        "Requires `campaigns.update`. For a round that is not in the menu, such as a Figma "
        "test. AI finds the closest kind of round. "
        "Changes nothing: read the option with `GET /round-requests/{job_id}`, and "
        "add it with `PUT /campaigns/{campaign_id}/steps`. A second request while "
        "the first is unfinished returns the first."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: AI_CONFLICT,
            422: INVALID,
        }
    ),
)
async def request_round(
    campaign_id: IdStr,
    data: RoundRequestCreate,
    context: CanUpdate,
    session: DbSession,
    job_id: SetupJobId = None,
) -> ApiResponse[job_schemas.JobQueued]:
    try:
        result = await service.request_match(
            session, context, campaign_id, job_id, data.request
        )
        return success(
            RoundMessage.MATCH_STARTED, _queued(result), status.HTTP_202_ACCEPTED
        )
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/round-requests/{job_id}",
    operation_id="get_round_request",
    summary="Get the options for a requested round",
    description=(
        "Requires `campaigns.update`. Ask again every few seconds until `status` is `done` or "
        "`failed`."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            422: INVALID,
        }
    ),
)
async def get_round_request(
    job_id: IdStr,
    context: CanUpdate,
    session: DbSession,
) -> ApiResponse[RoundRequestRead]:
    try:
        result = await service.read_match(session, context, job_id)
        return success(RoundMessage.MATCH_FETCHED, result)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/rounds/{step_id}/suggestions",
    status_code=status.HTTP_202_ACCEPTED,
    operation_id="suggest_round_content",
    summary="Get new content for one round from AI",
    description=(
        "Requires `campaigns.update`. Not for an `interview`: AI writes its questions while it "
        "runs, so the answer is 409. Replaces the content of this round only, and removes its "
        "approval. When a person changed the content, the answer is 409 with "
        "`data.needs_confirmation`: ask, then send `replace_edits=true`. "
        "Follow the job with `GET /background-jobs/{job_id}`, then load the rounds again. "
        "`number_of_problems` is only for a `work_task` with code: AI then writes exactly "
        "so many coding problems. Leave it out and AI chooses what fits in the minutes. "
        "AI always keeps the `submit_as` of the round. While that is empty, AI chooses, and "
        "the choice is saved in the round. When the choice does not fit the job well, "
        "`content.kind_note` says why. A `project` round is 409 while projects are not "
        "available."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: AI_CONFLICT,
            422: f"{INVALID}. Also for `number_of_problems` in another kind of round, when "
            "`submit_as` is not `code`, or while code cannot be run",
        }
    ),
)
async def suggest_round_content(
    step_id: IdStr,
    context: CanUpdate,
    session: DbSession,
    replace_edits: ReplaceEdits = False,
    number_of_problems: Annotated[
        int | None,
        Query(ge=1, le=MAX_CODE_PROBLEMS, description="Coding problems of the round"),
    ] = None,
) -> ApiResponse[job_schemas.JobQueued]:
    try:
        result = await service.request_content(
            session,
            context,
            step_id,
            replace_edits=replace_edits,
            number_of_problems=number_of_problems,
        )
        return success(
            RoundMessage.CONTENT_STARTED, _queued(result), status.HTTP_202_ACCEPTED
        )
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/rounds/{step_id}/project/check",
    status_code=status.HTTP_202_ACCEPTED,
    operation_id="check_round_project",
    summary="Check the tests of code or a project",
    description=(
        "Requires `campaigns.update`. Save the content first: a change of the tests or "
        "the solution already starts this by itself. Runs the saved tests with the saved "
        "solution: all must pass, and for a project not all may pass with the starter "
        f"files. {FOLLOW} Then `test_count` of `content.project`, or of each problem in "
        "`content.code_tasks`, has a number when it is fine, and `check_problems` says "
        "what is wrong when it is not. It never changes the files or the approval."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: "Not code or a project, no hidden tests or solution are saved, code cannot run, the job is "
            "finalised, or people can already apply",
            422: INVALID,
            503: "Projects cannot run right now",
        }
    ),
)
async def check_round_project(
    step_id: IdStr, context: CanUpdate, session: DbSession
) -> ApiResponse[job_schemas.JobQueued]:
    try:
        result = await service.request_project_check(session, context, step_id)
        return success(
            RoundMessage.CHECK_STARTED, _queued(result), status.HTTP_202_ACCEPTED
        )
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/rounds/{step_id}/questions/{question_id}/suggestions",
    status_code=status.HTTP_202_ACCEPTED,
    operation_id="suggest_round_question",
    summary="Get another question from AI",
    description=(
        "Requires `campaigns.update`. Replaces one question of a test with a new "
        "one about the same skill. It keeps its ID, place and type, and the round must be "
        "approved again."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: AI_CONFLICT,
            422: INVALID,
        }
    ),
)
async def suggest_round_question(
    step_id: IdStr,
    question_id: IdStr,
    context: CanUpdate,
    session: DbSession,
) -> ApiResponse[job_schemas.JobQueued]:
    try:
        result = await service.request_question(session, context, step_id, question_id)
        return success(
            RoundMessage.QUESTION_STARTED, _queued(result), status.HTTP_202_ACCEPTED
        )
    except Exception as exc:
        raise_api_error(exc)


@router.put(
    "/rounds/{step_id}/content",
    operation_id="save_round_content",
    summary="Save the content of a round",
    description=(
        "Requires `campaigns.update`. Only for `work_task` and "
        "`group_discussion`; a test and an interview have questions, with their own APIs. "
        "`content.kind` must be the kind of the round. The marks of a work task may differ "
        "from 100 until the round is approved. A group discussion is one candidate with 2 "
        "to 5 AI people: the topic, the people, their voices and the moderator. It takes "
        "the minutes of the round, 5 to 20. `GET /discussion-voices` has the voices and a "
        "setup to start with. A change removes the approval of this round. "
        "`content.submit_as` is also saved as `submit_as` of the round."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: CONFLICT,
            422: INVALID,
        }
    ),
)
async def save_round_content(
    step_id: IdStr,
    data: RoundContentUpdate,
    context: CanUpdate,
    session: DbSession,
) -> ApiResponse[JobRounds]:
    try:
        result = await service.save_content(
            session, context, step_id, data.content, data.updated_at
        )
        return success(RoundMessage.SAVED, result)
    except Exception as exc:
        raise_api_error(exc)


@router.put(
    "/rounds/{step_id}/interview-setup",
    operation_id="save_interview_setup",
    summary="Save the interviewers of an AI interview",
    description=(
        "Requires `campaigns.update`. Choose 1 to 5 interviewers, the part each one leads, "
        "and the share of questions about the resume. Do it before AI writes the questions: "
        "it writes them for these interviewers. A change removes the approval of this round. "
        "A group discussion is a round of its own, not a part of an interview. "
        "AI writes their questions during the interview, so nothing is prepared."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: CONFLICT,
            422: INVALID,
        }
    ),
)
async def save_interview_setup(
    step_id: IdStr,
    data: InterviewSetupUpdate,
    context: CanUpdate,
    session: DbSession,
) -> ApiResponse[JobRounds]:
    try:
        result = await service.save_interview_setup(
            session, context, step_id, data, data.updated_at
        )
        return success(RoundMessage.INTERVIEW_SETUP_SAVED, result)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/rounds/{step_id}/approval",
    operation_id="approve_round",
    summary="Approve the content of a round",
    description=(
        "Requires `campaigns.update`. Approve the rounds of the job first. Also approves every "
        "draft question of the round. 409 with `data.problems` when something is missing. "
        "Approving twice keeps the first approval."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: CONFLICT,
            422: INVALID,
        }
    ),
)
async def approve_round(
    step_id: IdStr,
    data: VersionRequest,
    context: CanUpdate,
    session: DbSession,
) -> ApiResponse[JobRounds]:
    try:
        result = await service.approve_round(session, context, step_id, data.updated_at)
        return success(RoundMessage.APPROVED, result)
    except Exception as exc:
        raise_api_error(exc)


@router.delete(
    "/rounds/{step_id}/approval",
    operation_id="reopen_round",
    summary="Remove the approval of a round",
    description=(
        "Requires `campaigns.update`. Not possible once people can apply for the job."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: CONFLICT,
            422: INVALID,
        }
    ),
)
async def reopen_round(
    step_id: IdStr,
    context: CanUpdate,
    session: DbSession,
) -> ApiResponse[JobRounds]:
    try:
        result = await service.reopen_round(session, context, step_id)
        return success(RoundMessage.REOPENED, result)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/campaigns/{campaign_id}/finalisation",
    operation_id="finalise_job",
    summary="Finalise a job",
    description=(
        "Requires `campaigns.update`. The last step before publishing. Skills, rounds and the "
        "content of every round must be approved; if not, the answer is 409 and `data.missing` "
        "lists `{step, job_id, text}`. A finalised job is read only until it is reopened. A "
        "job with a round that cannot run on Verviq yet can be finalised, but not published. "
        "The hiring setup of a job opens as soon as it is finalised, so there such a round "
        "is listed in `data.missing`."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: CONFLICT,
            422: INVALID,
        }
    ),
)
async def finalise_job(
    campaign_id: IdStr,
    data: VersionRequest,
    context: CanUpdate,
    session: DbSession,
    job_id: SetupJobId = None,
) -> ApiResponse[JobRounds]:
    try:
        result = await service.finalise_job(
            session, context, campaign_id, job_id, data.updated_at
        )
        return success(RoundMessage.FINALISED, result)
    except Exception as exc:
        raise_api_error(exc)


@router.delete(
    "/campaigns/{campaign_id}/finalisation",
    operation_id="reopen_job",
    summary="Reopen a finalised job",
    description=(
        "Requires `campaigns.update`. The approvals stay until something changes. Not possible "
        "once people can apply for the job."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: CONFLICT,
            422: INVALID,
        }
    ),
)
async def reopen_job(
    campaign_id: IdStr,
    context: CanUpdate,
    session: DbSession,
    job_id: SetupJobId = None,
) -> ApiResponse[JobRounds]:
    try:
        result = await service.reopen_job(session, context, campaign_id, job_id)
        return success(RoundMessage.JOB_REOPENED, result)
    except Exception as exc:
        raise_api_error(exc)
