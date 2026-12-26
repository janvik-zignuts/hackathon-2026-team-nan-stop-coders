import asyncio
import json
import logging
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import PurePosixPath
from typing import Any

from sqlalchemy import ColumnElement, and_, exists, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.ai.client import InputFile
from src.ai.config import ai_settings
from src.ai.constants import AIErrorCode
from src.ai.exceptions import AIError
from src.ai.service import generate
from src.attempts import service
from src.attempts.constants import (
    AI_CALLS_AT_ONCE,
    CLOSE_EXPIRED_BATCH,
    CODE_MARKING_FEATURE,
    CODE_MARKING_INSTRUCTIONS,
    CODE_MARKING_PROMPT_VERSION,
    CRITERIA_KINDS,
    DROP_AFTER,
    INTERVIEW_OVERTIME,
    LATE_ANSWER_ALLOWANCE,
    MARK_ATTEMPT_JOB,
    MARKING_FEATURE,
    MARKING_INSTRUCTIONS,
    MARKING_PROMPT_VERSION,
    MAX_GIVEN_FOR_AI,
    MAX_PROJECT_FOR_AI,
    QUOTE_NEEDED_FROM,
    RECONNECT_LIMIT,
    RESULT_MARKING_FEATURE,
    RESULT_MARKING_INSTRUCTIONS,
    RESULT_MARKING_PROMPT_VERSION,
    AttemptState,
    MarkedBy,
    SubmittedBy,
)
from src.attempts.models import Attempt, Mark, TestAnswer
from src.attempts.schemas import (
    SuggestedCriterionMark,
    SuggestedMark,
    SuggestedResult,
)
from src.attempts.utils import is_quote_in, mentions_honesty
from src.background_jobs.constants import JobStatus
from src.background_jobs.models import BackgroundJob
from src.campaigns.constants import (
    CALL_KINDS,
    StepKind,
)
from src.campaigns.models import CampaignSkill, CampaignStep
from src.candidates.models import Application
from src.code_runs import service as code_run_service
from src.code_runs import tasks as code_run_tasks
from src.code_runs.constants import CodeRunMessage
from src.code_runs.models import CodeRun
from src.code_runs.utils import can_run, list_hidden_tests, list_problems
from src.database import async_session_factory
from src.e2b.exceptions import E2BError
from src.exceptions import ExternalServiceError
from src.files import service as file_service
from src.files.constants import WORK_MIME_TYPES
from src.files.models import FileAsset
from src.gd_evaluations.constants import EvaluationStatus as DiscussionStatus
from src.gd_evaluations.models import DiscussionEvaluation
from src.interviews.constants import TurnKind
from src.interviews.models import CandidateQuestion, InterviewTurn
from src.projects import tasks as project_tasks
from src.projects import utils as project_utils
from src.projects.constants import ProjectKit, ProjectMessage, RunKind
from src.projects.models import ProjectRun
from src.questions.constants import QuestionType
from src.questions.models import InterviewQuestion, TestQuestion
from src.reports import service as report_service
from src.storage import client as storage_client
from src.storage.exceptions import StorageError
from src.voice_interviews.constants import RUNNING_STATUSES
from src.voice_interviews.models import VoiceSession
from src.work_tasks.models import WorkFile, WorkSubmission
from src.work_tasks.utils import list_code_answers, prepare_picture, read_text

logger = logging.getLogger(__name__)

# Marks


@dataclass
class AnswerToMark:
    """Everything the AI may see about one answer. Never the candidate's name."""

    mark_id: str
    question: str
    skill: str
    score_guide: Any
    expected_points: list[str]
    answer: str
    # A voice interview can ask more than one
    follow_ups: list[tuple[str, str]] = field(default_factory=list)
    # Only for code: the language, the starter code and the examples
    code: dict[str, Any] | None = None


@dataclass
class ResultToMark:
    """A whole round that is marked with its scoring guide. Never a name."""

    # By line of the scoring guide, only those without a mark
    mark_ids: dict[int, str]
    content: dict[str, Any]
    own_words: list[str]
    # Handed in by the candidate: place in the storage
    picture_keys: list[str] = field(default_factory=list)
    # Given by HR: place in the storage, by name
    given_keys: dict[str, str] = field(default_factory=dict)
    pictures: list[InputFile] = field(default_factory=list)


# A person's mark, or an earlier suggestion, is never replaced
UNTOUCHED = and_(
    Mark.score.is_(None),
    Mark.marked_by == MarkedBy.PERSON,
    Mark.changed_at.is_(None),
    Mark.changed_by.is_(None),
    Mark.deleted_at.is_(None),
)


async def mark_attempt(job: BackgroundJob) -> None:
    """Run the hidden tests of a work task, and suggest the marks that need judgement.

    A person can change every mark.
    """
    code_error = await _mark_code_tasks(job) or await _mark_project(job)
    if (
        ai_settings.AI_PROVIDER == "demo"
        or not ai_settings.OPEN_AI_API_KEY.get_secret_value()
    ):
        if code_error is not None:
            raise code_error
        # People mark the rest. Until then the report shows what is there
        await queue_recommendation(job.subject_id, job.organisation_id)
        return
    result = await _load_result(job)
    if result is not None:
        if result.mark_ids:
            await _load_files(result, job)
        await _mark_result(result, job.organisation_id)
        if code_error is not None:
            raise code_error
        await queue_recommendation(job.subject_id, job.organisation_id)
        return
    answers = await _load_answers(job)
    limit = asyncio.Semaphore(AI_CALLS_AT_ONCE)
    async with asyncio.TaskGroup() as group:
        tasks = [
            group.create_task(_mark_answer(answer, job.organisation_id, limit))
            for answer in answers
        ]
    errors: list[ExternalServiceError] = [
        error for task in tasks if (error := task.result()) is not None
    ]
    if code_error is not None:
        errors.append(code_error)
    if errors:
        # The other marks are saved, so a new try only asks for the missing ones
        raise next((error for error in errors if error.can_retry), errors[0])
    await queue_recommendation(job.subject_id, job.organisation_id)


async def queue_recommendation(attempt_id: str, organisation_id: str | None) -> None:
    """After the last round, AI sums up the whole application for the recruiter.

    Marks and the score of a group discussion are made at the same time. Whichever is
    done last starts it, so that it knows the whole score.
    """
    async with async_session_factory() as session:
        application = await session.scalar(
            select(Application)
            .join(Attempt, Attempt.application_id == Application.id)
            .where(
                Attempt.id == attempt_id,
                Attempt.state == AttemptState.SUBMITTED,
                Attempt.deleted_at.is_(None),
                Application.organisation_id == organisation_id,
                Application.deleted_at.is_(None),
                Application.withdrawn_at.is_(None),
            )
        )
        if application is None:
            return
        is_waiting = await session.scalar(
            select(
                or_(
                    exists().where(
                        VoiceSession.attempt_id == attempt_id,
                        VoiceSession.deleted_at.is_(None),
                        DiscussionEvaluation.session_id == VoiceSession.id,
                        DiscussionEvaluation.is_current,
                        DiscussionEvaluation.status == DiscussionStatus.PROCESSING,
                        DiscussionEvaluation.deleted_at.is_(None),
                    ),
                    # A running one could be at this very check, so it does not wait
                    exists().where(
                        BackgroundJob.kind == MARK_ATTEMPT_JOB,
                        BackgroundJob.subject_id == attempt_id,
                        BackgroundJob.status == JobStatus.QUEUED,
                        BackgroundJob.deleted_at.is_(None),
                    ),
                )
            )
        )
        if is_waiting:
            return
        await report_service.queue_report_when_finished(
            session, application, actor_id=None
        )
        await session.commit()


async def _load_answers(job: BackgroundJob) -> list[AnswerToMark]:
    async with async_session_factory() as session:
        attempt_id = await session.scalar(
            select(Attempt.id)
            .join(Application, Application.id == Attempt.application_id)
            .where(
                Attempt.id == job.subject_id,
                Attempt.state == AttemptState.SUBMITTED,
                Attempt.deleted_at.is_(None),
                Application.organisation_id == job.organisation_id,
                Application.deleted_at.is_(None),
                Application.withdrawn_at.is_(None),
            )
        )
        if attempt_id is None:
            return []

        test_rows = await session.execute(
            select(Mark.id, TestQuestion, TestAnswer.value, CampaignSkill)
            .join(TestQuestion, TestQuestion.id == Mark.question_id)
            .join(
                TestAnswer,
                and_(
                    TestAnswer.attempt_id == Mark.attempt_id,
                    TestAnswer.question_id == Mark.question_id,
                ),
            )
            .join(CampaignSkill, CampaignSkill.id == TestQuestion.skill_id)
            .where(
                Mark.attempt_id == attempt_id,
                UNTOUCHED,
                TestQuestion.type != QuestionType.CHOICE,
                TestQuestion.deleted_at.is_(None),
                TestAnswer.deleted_at.is_(None),
                CampaignSkill.deleted_at.is_(None),
            )
        )
        answers = [
            AnswerToMark(
                mark_id=mark_id,
                question=question.body,
                skill=skill.name,
                score_guide=skill.score_guide,
                expected_points=question.expected_points,
                # Code of a test is not run. AI reads it like a written answer
                answer=value.get(
                    "code" if question.type == QuestionType.CODE else "text", ""
                ),
                code=_describe_code(question, value)
                if question.type == QuestionType.CODE
                else None,
            )
            for mark_id, question, value, skill in test_rows
        ]

        turn_rows = await session.execute(
            select(
                Mark.id,
                InterviewTurn,
                CampaignSkill,
                InterviewQuestion.expected_points,
                CandidateQuestion.expected_points,
                TestQuestion.expected_points,
            )
            .join(InterviewTurn, InterviewTurn.id == Mark.turn_id)
            .join(CampaignSkill, CampaignSkill.id == InterviewTurn.skill_id)
            .outerjoin(
                InterviewQuestion,
                and_(
                    InterviewQuestion.id == InterviewTurn.question_id,
                    InterviewQuestion.deleted_at.is_(None),
                ),
            )
            .outerjoin(
                CandidateQuestion,
                and_(
                    CandidateQuestion.id == InterviewTurn.candidate_question_id,
                    CandidateQuestion.deleted_at.is_(None),
                ),
            )
            # The question about the candidate's own test answer
            .outerjoin(
                TestQuestion,
                and_(
                    TestQuestion.id == InterviewTurn.test_question_id,
                    TestQuestion.deleted_at.is_(None),
                ),
            )
            .where(
                Mark.attempt_id == attempt_id,
                UNTOUCHED,
                InterviewTurn.deleted_at.is_(None),
                CampaignSkill.deleted_at.is_(None),
            )
        )
        follow_ups: dict[str, list[tuple[str, str]]] = defaultdict(list)
        for turn in await session.scalars(
            select(InterviewTurn)
            .where(
                InterviewTurn.attempt_id == attempt_id,
                InterviewTurn.kind == TurnKind.FOLLOW_UP,
                InterviewTurn.deleted_at.is_(None),
            )
            .order_by(InterviewTurn.position)
        ):
            follow_ups[turn.parent_id or ""].append((turn.body, turn.answer))
        for mark_id, turn, skill, points, resume_points, test_points in turn_rows:
            answers.append(
                AnswerToMark(
                    mark_id=mark_id,
                    question=turn.body,
                    skill=skill.name,
                    score_guide=skill.score_guide,
                    expected_points=points or resume_points or test_points or [],
                    answer=turn.answer,
                    follow_ups=follow_ups[turn.id],
                )
            )
    # A skipped answer stays without a mark until a person decides
    return [answer for answer in answers if answer.answer.strip()]


def _describe_code(question: TestQuestion, value: dict[str, Any]) -> dict[str, Any]:
    task = question.code or {}
    language = value.get("language", "")
    return {
        "language": language,
        "starter_code": (task.get("starter") or {}).get(language, ""),
        "examples": task.get("sample_tests") or [],
    }


# Hidden tests of a work task


async def _mark_code_tasks(job: BackgroundJob) -> E2BError | None:
    """Run the hidden tests of each coding problem. A problem of E2B is returned.

    They mark the lines with `by_tests`. Each result is saved at once, so a new try of the
    job only runs what is missing.
    """
    async with async_session_factory() as session:
        row = (
            await session.execute(
                select(Attempt.id, CampaignStep.content, WorkSubmission)
                .join(CampaignStep, CampaignStep.id == Attempt.step_id)
                .join(Application, Application.id == Attempt.application_id)
                .join(WorkSubmission, WorkSubmission.attempt_id == Attempt.id)
                .where(
                    Attempt.id == job.subject_id,
                    Attempt.state == AttemptState.SUBMITTED,
                    Attempt.deleted_at.is_(None),
                    CampaignStep.kind == StepKind.WORK_TASK,
                    WorkSubmission.deleted_at.is_(None),
                    Application.organisation_id == job.organisation_id,
                    Application.deleted_at.is_(None),
                    Application.withdrawn_at.is_(None),
                )
            )
        ).one_or_none()
        if row is None:
            return None
        attempt_id, content, saved = row
        tests = list_hidden_tests(content)
        answers = {answer["problem"]: answer for answer in list_code_answers(saved)}
        if not tests or not answers:
            # Without any code, those lines wait for a person
            return None
        lines = await _list_untouched(session, attempt_id, content)
        finished = await code_run_service.list_final_runs(session, [attempt_id])
    runs = {number: run for (_, _, number), run in finished.items()}
    # The problems that give the mark of each line
    wanted = {
        mark_id: [content["criteria"][line]["problem"]]
        if content["criteria"][line].get("problem")
        else list(tests)
        for line, mark_id in lines.items()
    }
    error = None
    for number in sorted({number for row in wanted.values() for number in row}):
        if number in runs or number not in tests:
            continue
        answer = answers.get(number, {"language": "", "code": ""})
        if not answer["code"].strip():
            # Left empty, and others were done: nothing passes
            outcome = code_run_tasks.Outcome()
        elif not can_run(answer["language"]):
            continue
        else:
            try:
                outcome = await code_run_tasks.run_tests(
                    answer["language"], answer["code"], tests[number]
                )
            except E2BError as exc:
                error = exc
                break
        run = await _save_final_run(attempt_id, number, answer, outcome)
        if run is None:
            return None
        runs[number] = run
    async with async_session_factory() as session:
        for mark_id, numbers in wanted.items():
            # A line waits for a person when a problem of it could not run
            if any(number not in runs for number in numbers):
                continue
            passed = sum(
                code_run_service.count_passed(runs[number].results or [])
                for number in numbers
            )
            await _save_test_marks(
                session,
                [mark_id],
                passed=passed,
                total=sum(len(tests[number]) for number in numbers),
                reason=_describe_runs([runs[number] for number in numbers], tests),
            )
        await session.commit()
    return error


def _describe_runs(
    runs: Sequence[CodeRun], tests: dict[int, list[dict[str, Any]]]
) -> str:
    if len(runs) == 1 and runs[0].compile_error:
        return CodeRunMessage.TESTS_NOT_COMPILED
    if len(runs) == 1 and not runs[0].code.strip():
        return CodeRunMessage.TESTS_NO_CODE
    return CodeRunMessage.TESTS_PASSED.format(
        passed=sum(code_run_service.count_passed(run.results or []) for run in runs),
        total=sum(len(tests[run.problem]) for run in runs),
    )


async def _save_final_run(
    attempt_id: str,
    problem: int,
    answer: dict[str, Any],
    outcome: code_run_tasks.Outcome,
) -> CodeRun | None:
    """None when the person's data was deleted in the meantime."""
    async with async_session_factory() as session:
        # A deletion locks the application too, so it cannot miss this row
        is_there = await session.scalar(
            select(Application.id)
            .join(Attempt, Attempt.application_id == Application.id)
            .where(
                Attempt.id == attempt_id,
                Attempt.deleted_at.is_(None),
                Application.deleted_at.is_(None),
                Application.withdrawn_at.is_(None),
            )
            .with_for_update(of=Application, read=True)
        )
        if is_there is None:
            return None
        run = CodeRun(
            attempt_id=attempt_id,
            problem=problem,
            is_final=True,
            language=answer["language"],
            code=answer["code"],
            results=outcome.results,
            compile_error=outcome.compile_error,
            finished_at=datetime.now(UTC),
        )
        run.mark_created(None)
        session.add(run)
        await session.commit()
        return run


async def _list_untouched(
    session: AsyncSession, attempt_id: str, content: dict[str, Any]
) -> dict[int, str]:
    """The marks that the hidden tests still have to give, by line of the guide."""
    marks = await session.execute(
        select(Mark.criterion, Mark.id).where(
            Mark.attempt_id == attempt_id,
            Mark.criterion.in_(_list_test_lines(content)),
            UNTOUCHED,
        )
    )
    return {line: mark_id for line, mark_id in marks if line is not None}


async def _save_test_marks(
    session: AsyncSession,
    mark_ids: Sequence[str],
    *,
    passed: int,
    total: int,
    reason: str,
) -> bool:
    """False when a person marked every line in the meantime."""
    is_saved = False
    for mark_id in mark_ids:
        is_saved |= await _save_mark(
            session,
            mark_id,
            marked_by=MarkedBy.TESTS,
            # Rounded down, so only work that passes everything gets 100
            score=passed * 100 // total if total else 0,
            reason=reason,
        )
    return is_saved


async def _mark_project(job: BackgroundJob) -> E2BError | None:
    """Run the hidden tests of a project. They mark the lines with `by_tests`."""
    async with async_session_factory() as session:
        row = (
            await session.execute(
                select(Attempt.id, CampaignStep.content, WorkSubmission.project_files)
                .join(CampaignStep, CampaignStep.id == Attempt.step_id)
                .join(Application, Application.id == Attempt.application_id)
                .join(WorkSubmission, WorkSubmission.attempt_id == Attempt.id)
                .where(
                    Attempt.id == job.subject_id,
                    Attempt.state == AttemptState.SUBMITTED,
                    Attempt.deleted_at.is_(None),
                    CampaignStep.kind == StepKind.WORK_TASK,
                    WorkSubmission.deleted_at.is_(None),
                    WorkSubmission.project_files.is_not(None),
                    Application.organisation_id == job.organisation_id,
                    Application.deleted_at.is_(None),
                    Application.withdrawn_at.is_(None),
                )
            )
        ).one_or_none()
        if row is None:
            return None
        attempt_id, content, saved = row
        project = content.get("project")
        lines = await _list_untouched(session, attempt_id, content)
        # Those of a coding problem are not about the project
        mark_ids = [
            mark_id
            for line, mark_id in lines.items()
            if not content["criteria"][line].get("problem")
        ]
    if not project or not project_utils.can_run():
        return None
    await project_tasks.close_preview(attempt_id)
    hidden = project_utils.as_files(project["hidden_tests"])
    if not mark_ids or not hidden:
        return None
    kit = ProjectKit(project["kit"])
    # A file of the start that the candidate removed stays removed
    files = project_utils.add_hidden_tests(kit, project_utils.as_files(saved), hidden)
    try:
        outcome = await project_tasks.run_tests(kit, files)
    except E2BError as exc:
        return exc
    passed = project_utils.count_passed(outcome.results)
    total = project_utils.count_total(outcome.results, project.get("test_count"))
    reason = ProjectMessage.TESTS_NOT_RUN
    if outcome.results:
        reason = ProjectMessage.TESTS_PASSED.format(passed=passed, total=total)
    async with async_session_factory() as session:
        is_saved = await _save_test_marks(
            session, mark_ids, passed=passed, total=total, reason=reason
        )
        if is_saved:
            run = ProjectRun(
                attempt_id=attempt_id,
                kind=RunKind.FINAL,
                results=outcome.results,
                output=outcome.output,
                finished_at=datetime.now(UTC),
            )
            run.mark_created(None)
            session.add(run)
        await session.commit()
    return None


def _list_test_lines(content: dict[str, Any]) -> list[int]:
    """The lines of the scoring guide that the hidden tests mark."""
    if not list_hidden_tests(content) and not (content.get("project") or {}).get(
        "hidden_tests"
    ):
        return []
    return [
        number
        for number, line in enumerate(content.get("criteria", []))
        if line.get("by_tests")
    ]


async def _load_result(job: BackgroundJob) -> ResultToMark | None:
    """What the candidate did in a round with a scoring guide. None for other rounds."""
    async with async_session_factory() as session:
        row = (
            await session.execute(
                select(Attempt.id, CampaignStep)
                .join(CampaignStep, CampaignStep.id == Attempt.step_id)
                .join(Application, Application.id == Attempt.application_id)
                .where(
                    Attempt.id == job.subject_id,
                    Attempt.state == AttemptState.SUBMITTED,
                    Attempt.deleted_at.is_(None),
                    CampaignStep.kind.in_(CRITERIA_KINDS),
                    Application.organisation_id == job.organisation_id,
                    Application.deleted_at.is_(None),
                    Application.withdrawn_at.is_(None),
                )
            )
        ).one_or_none()
        if row is None:
            return None
        attempt_id, step = row
        marks = await session.execute(
            select(Mark.criterion, Mark.id).where(
                Mark.attempt_id == attempt_id, Mark.criterion.is_not(None), UNTOUCHED
            )
        )
        mark_ids = {number: mark_id for number, mark_id in marks if number is not None}
        if not mark_ids:
            return ResultToMark(mark_ids={}, content={}, own_words=[])
        skills = {
            skill.id: skill
            for skill in await session.scalars(
                select(CampaignSkill).where(
                    CampaignSkill.campaign_job_id == step.campaign_job_id,
                    CampaignSkill.deleted_at.is_(None),
                )
            )
        }
        content, own_words = await _read_work(session, attempt_id, step)
        picture_keys = await _list_picture_keys(session, attempt_id)
        given_keys = await _list_given_keys(session, job, step)

    # Without a sandbox, a person marks those lines: AI cannot say what works
    for number in _list_test_lines(step.content):
        mark_ids.pop(number, None)
    criteria = []
    for number, line in enumerate(step.content.get("criteria", [])):
        if number not in mark_ids:
            continue
        skill = skills.get(line["skill_id"])
        criteria.append(
            {
                "number": number,
                "look_for": line["text"],
                "skill": skill.name if skill else "",
                "score_guide": skill.score_guide if skill else None,
            }
        )
    return ResultToMark(
        mark_ids=mark_ids,
        content={"round": step.name, "criteria": criteria, **content},
        own_words=[words for words in own_words if words.strip()],
        picture_keys=picture_keys,
        given_keys=given_keys,
    )


async def _list_picture_keys(session: AsyncSession, attempt_id: str) -> list[str]:
    return list(
        await session.scalars(
            select(FileAsset.storage_key)
            .join(WorkFile, WorkFile.file_id == FileAsset.id)
            .where(
                WorkFile.attempt_id == attempt_id,
                WorkFile.deleted_at.is_(None),
                FileAsset.deleted_at.is_(None),
                FileAsset.mime_type.startswith("image/"),
            )
            .order_by(WorkFile.created_at, WorkFile.id)
        )
    )


async def _list_given_keys(
    session: AsyncSession, job: BackgroundJob, step: CampaignStep
) -> dict[str, str]:
    attachments = step.content.get("attachments") or []
    if not attachments or job.organisation_id is None:
        return {}
    files = await file_service.list_task_files(
        session, job.organisation_id, [row["id"] for row in attachments]
    )
    return {file.filename: file.storage_key for file in files.values()}


async def _load_files(result: ResultToMark, job: BackgroundJob) -> None:
    """Get the pictures of the candidate and the text of the files of HR.

    No database session is open. A file that cannot be read is named as such, and a
    person marks the lines that need it.
    """
    not_readable = result.content.get("not_readable", [])
    for key in result.picture_keys:
        content = await _download(key, job)
        data = await asyncio.to_thread(prepare_picture, content) if content else None
        if data is None:
            not_readable.append("A picture")
            continue
        number = len(result.pictures) + 1
        result.pictures.append(InputFile(f"{number}.jpg", "image/jpeg", data))
    if result.pictures:
        result.content["pictures"] = len(result.pictures)
    given = []
    room = MAX_GIVEN_FOR_AI
    for name, key in result.given_keys.items():
        extension = PurePosixPath(key).suffix
        content = None
        if not WORK_MIME_TYPES.get(extension, "").startswith("image/"):
            content = await _download(key, job)
        text = await asyncio.to_thread(read_text, content, extension) if content else ""
        given.append({"name": name, "text": text[:room]})
        room = max(0, room - len(text))
    if given:
        result.content["given_files"] = given


async def _download(key: str, job: BackgroundJob) -> bytes | None:
    try:
        return await storage_client.download(key)
    except StorageError as exc:
        if exc.can_retry and job.attempts < job.max_attempts:
            raise
        # The rest of the work can still be marked
        logger.warning("A file was not read for marking: %s", exc.code)
        return None


async def _read_work(
    session: AsyncSession, attempt_id: str, step: CampaignStep
) -> tuple[dict[str, Any], list[str]]:
    saved = await session.scalar(
        select(WorkSubmission).where(
            WorkSubmission.attempt_id == attempt_id, WorkSubmission.deleted_at.is_(None)
        )
    )
    files = (
        await session.execute(
            select(FileAsset.mime_type, WorkFile.text_content)
            .join(FileAsset, FileAsset.id == WorkFile.file_id)
            .where(WorkFile.attempt_id == attempt_id, WorkFile.deleted_at.is_(None))
            .order_by(WorkFile.created_at, WorkFile.id)
        )
    ).all()
    # Without the file name, which can hold the candidate's name
    not_readable = [
        f"A file ({mime})"
        for mime, text in files
        # Pictures are shown to the AI
        if not text.strip() and not mime.startswith("image/")
    ]
    if saved is not None and saved.link:
        not_readable.append("A web page that the candidate linked")
    texts = [text for _, text in files if text.strip()]
    project = _read_project(step, saved)
    answers = list_code_answers(saved) if saved else []
    return (
        {
            "brief": step.content.get("brief", ""),
            "text": saved.body if saved else "",
            "code": _describe_problems(step, answers),
            "files": texts,
            "project": project,
            "not_readable": not_readable,
        },
        [
            *([saved.body] if saved else []),
            *(answer["code"] for answer in answers),
            *texts,
            *(file["content"] for file in project),
        ],
    )


def _describe_problems(
    step: CampaignStep, answers: Sequence[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Each coding problem with what the candidate wrote for it."""
    if not answers:
        return []
    written = {answer["problem"]: answer for answer in answers}
    return [
        {
            "problem": number,
            "title": problem.get("title", ""),
            "description": problem.get("description", ""),
            "language": written.get(number, {}).get("language", ""),
            "code": written.get(number, {}).get("code", ""),
        }
        for number, problem in enumerate(list_problems(step.content) or [{}], start=1)
    ]


def _read_project(
    step: CampaignStep, saved: WorkSubmission | None
) -> list[dict[str, str]]:
    """The files that the candidate made or changed, cut when they are very long."""
    project = step.content.get("project")
    if not project or saved is None or not saved.project_files:
        return []
    starter = project_utils.as_files(project["starter_files"])
    room = MAX_PROJECT_FOR_AI
    files = []
    for file in project_utils.list_changed(
        starter, project_utils.as_files(saved.project_files)
    ):
        if room <= 0:
            break
        files.append({"path": file.path, "content": file.content[:room]})
        room -= len(file.content)
    return files


async def _mark_result(result: ResultToMark, organisation_id: str | None) -> None:
    # Only a link, for example: a person has to look at it
    if not result.mark_ids or not (result.own_words or result.pictures):
        return
    try:
        answer = await _ask_marks(result, organisation_id)
    except AIError as exc:
        if exc.code == AIErrorCode.REQUEST_REFUSED and result.pictures:
            # The chosen model may not accept pictures. The text can still be marked
            logger.warning("AI refused the pictures of a work task")
            result.pictures = []
            result.content["not_readable"].append("The pictures")
            result.content.pop("pictures")
            await _mark_result(result, organisation_id)
            return
        if exc.code == AIErrorCode.DECLINED:
            return
        raise
    async with async_session_factory() as session:
        for suggestion in answer.marks:
            # Each line once: the first suggestion counts
            mark_id = result.mark_ids.pop(suggestion.number, None)
            if mark_id is not None and _is_usable_line(suggestion, result):
                await _save_mark(
                    session,
                    mark_id,
                    score=suggestion.score,
                    reason=_describe_reason(suggestion, result),
                    quote=suggestion.quote.strip(),
                )
        await session.commit()


async def _ask_marks(
    result: ResultToMark, organisation_id: str | None
) -> SuggestedResult:
    return await generate(
        SuggestedResult,
        instructions=RESULT_MARKING_INSTRUCTIONS,
        content=json.dumps(result.content, ensure_ascii=False),
        feature=RESULT_MARKING_FEATURE,
        prompt_version=RESULT_MARKING_PROMPT_VERSION,
        organisation_id=organisation_id,
        pictures=result.pictures,
    )


def _shows_picture(suggestion: SuggestedCriterionMark, result: ResultToMark) -> bool:
    return suggestion.picture is not None and 1 <= suggestion.picture <= len(
        result.pictures
    )


def _describe_reason(suggestion: SuggestedCriterionMark, result: ResultToMark) -> str:
    reason = suggestion.reason.strip()
    if _shows_picture(suggestion, result) and not suggestion.quote.strip():
        # In place of a quote, so a person knows where to look
        return f"Picture {suggestion.picture}: {reason}"
    return reason


def _is_usable_line(suggestion: SuggestedCriterionMark, result: ResultToMark) -> bool:
    if suggestion.score is None or not 0 <= suggestion.score <= 100:
        return False
    if mentions_honesty(suggestion.reason):
        return False
    if not suggestion.quote.strip():
        return suggestion.score < QUOTE_NEEDED_FROM or _shows_picture(
            suggestion, result
        )
    return is_quote_in(suggestion.quote, result.own_words)


async def _mark_answer(
    answer: AnswerToMark, organisation_id: str | None, limit: asyncio.Semaphore
) -> AIError | None:
    """Mark one answer and save it at once. An AI problem is returned, not raised."""
    content = {
        "question": answer.question,
        "skill": answer.skill,
        "score_guide": answer.score_guide,
        "expected_points": [
            {"number": number, "point": point}
            for number, point in enumerate(answer.expected_points, start=1)
        ],
        "answer": answer.answer,
        **(answer.code or {}),
    }
    if len(answer.follow_ups) == 1:
        question, reply = answer.follow_ups[0]
        content["follow_up_question"] = question
        content["follow_up_answer"] = reply
    elif answer.follow_ups:
        content["follow_ups"] = [
            {"question": question, "answer": reply}
            for question, reply in answer.follow_ups
        ]
    async with limit:
        try:
            suggestion = await generate(
                SuggestedMark,
                instructions=CODE_MARKING_INSTRUCTIONS
                if answer.code
                else MARKING_INSTRUCTIONS,
                content=json.dumps(content, ensure_ascii=False),
                feature=CODE_MARKING_FEATURE if answer.code else MARKING_FEATURE,
                prompt_version=CODE_MARKING_PROMPT_VERSION
                if answer.code
                else MARKING_PROMPT_VERSION,
                organisation_id=organisation_id,
            )
        except AIError as exc:
            # A declined answer is one for a person; asking again would not help
            return None if exc.code == AIErrorCode.DECLINED else exc
    if _is_usable(suggestion, answer):
        await _save_suggestion(answer, suggestion)
    return None


def _is_usable(suggestion: SuggestedMark, answer: AnswerToMark) -> bool:
    return (
        0 <= suggestion.score <= 100
        and is_quote_in(
            suggestion.quote,
            [answer.answer, *(reply for _, reply in answer.follow_ups)],
        )
        and not mentions_honesty(suggestion.reason)
    )


async def _save_suggestion(answer: AnswerToMark, suggestion: SuggestedMark) -> None:
    covered = set(suggestion.covered_points)
    points = list(enumerate(answer.expected_points, start=1))
    async with async_session_factory() as session:
        await _save_mark(
            session,
            answer.mark_id,
            score=suggestion.score,
            reason=suggestion.reason.strip(),
            quote=suggestion.quote.strip(),
            covered_points=[point for number, point in points if number in covered],
            missed_points=[point for number, point in points if number not in covered],
        )
        await session.commit()


async def _save_mark(
    session: AsyncSession,
    mark_id: str,
    *,
    marked_by: MarkedBy = MarkedBy.AI,
    **values: Any,
) -> bool:
    """False when it was not saved, because a person was faster."""
    result = await session.execute(
        update(Mark)
        .where(
            Mark.id == mark_id,
            # A person may have marked it while the AI was working
            UNTOUCHED,
            # Or the candidate's data was removed
            exists().where(
                Attempt.id == Mark.attempt_id,
                Attempt.deleted_at.is_(None),
                Application.id == Attempt.application_id,
                Application.withdrawn_at.is_(None),
            ),
        )
        .values(marked_by=marked_by, updated_by=None, **values)
        .returning(Mark.id)
        .execution_options(synchronize_session=False)
    )
    return result.scalar_one_or_none() is not None


# Time limits


def _is_due(now: datetime) -> ColumnElement[bool]:
    """Attempts that need a change now. Only an interview can pause.

    A live voice interview has its own clock: `src/voice_interviews/tasks.py`.
    """
    is_by_voice = exists().where(
        VoiceSession.attempt_id == Attempt.id,
        VoiceSession.status.in_(RUNNING_STATUSES),
    )
    return ~is_by_voice & or_(
        and_(
            CampaignStep.kind.not_in(CALL_KINDS),
            Attempt.state == AttemptState.OPEN,
            Attempt.deadline_at < now - LATE_ANSWER_ALLOWANCE,
        ),
        and_(
            CampaignStep.kind.in_(CALL_KINDS),
            Attempt.state == AttemptState.OPEN,
            or_(
                Attempt.last_seen_at < now - DROP_AFTER,
                Attempt.deadline_at < now - INTERVIEW_OVERTIME,
            ),
        ),
        and_(
            CampaignStep.kind.in_(CALL_KINDS),
            Attempt.state == AttemptState.DROPPED,
            Attempt.last_seen_at < now - RECONNECT_LIMIT,
        ),
    )


async def close_expired() -> None:
    """Submit steps whose time is over, and notice interviews that lost contact."""
    last_id = ""
    while True:
        async with async_session_factory() as session:
            rows = await session.scalars(
                select(Attempt.id)
                .join(CampaignStep, CampaignStep.id == Attempt.step_id)
                .join(Application, Application.id == Attempt.application_id)
                .where(
                    Attempt.id > last_id,
                    Attempt.deleted_at.is_(None),
                    CampaignStep.deleted_at.is_(None),
                    Application.deleted_at.is_(None),
                    Application.withdrawn_at.is_(None),
                    _is_due(datetime.now(UTC)),
                )
                .order_by(Attempt.id)
                .limit(CLOSE_EXPIRED_BATCH)
            )
            attempt_ids = list(rows)
        for attempt_id in attempt_ids:
            try:
                await _close_one(attempt_id)
            except Exception as exc:
                # One broken attempt must not stop the others. Tried again in a minute
                logger.error("Attempt %s: %s", attempt_id, type(exc).__name__)
        if len(attempt_ids) < CLOSE_EXPIRED_BATCH:
            return
        last_id = attempt_ids[-1]


async def _close_one(attempt_id: str) -> None:
    async with async_session_factory() as session:
        now = datetime.now(UTC)
        # Checked again under the lock: the candidate may have come back or submitted
        row = (
            await session.execute(
                select(Attempt, CampaignStep)
                .join(CampaignStep, CampaignStep.id == Attempt.step_id)
                .where(
                    Attempt.id == attempt_id,
                    Attempt.deleted_at.is_(None),
                    _is_due(now),
                )
                .with_for_update(of=Attempt, skip_locked=True)
            )
        ).one_or_none()
        if row is None:
            return
        attempt, step = row[0], row[1]
        silent = now - attempt.last_seen_at
        if step.kind not in CALL_KINDS or silent <= DROP_AFTER:
            await service.finish_attempt(session, attempt, step, SubmittedBy.TIME)
        elif silent > RECONNECT_LIMIT:
            service.stop_session(attempt)
        else:
            attempt.state = AttemptState.DROPPED
            attempt.dropped_at = attempt.last_seen_at
            attempt.mark_updated(None)
        await session.commit()
