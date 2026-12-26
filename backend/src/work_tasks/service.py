import asyncio
import logging
from collections.abc import Collection
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from src.attempts import service as attempt_service
from src.attempts.constants import AttemptState
from src.attempts.exceptions import (
    AttemptFinishedError,
    InvalidFieldError,
    TimeUpError,
)
from src.attempts.models import Attempt
from src.auth.service import AuthContext
from src.campaigns.constants import StepKind
from src.campaigns.models import CampaignStep
from src.candidate_portal.dependencies import CandidateContext
from src.candidates import service as candidate_service
from src.code_runs.utils import can_run as can_run_code
from src.code_runs.utils import find_problem, list_languages, list_problems
from src.exceptions import NotFoundError
from src.files import service as file_service
from src.files.constants import MAX_FILE_SIZE, WORK_MIME_TYPES, FileKind
from src.files.models import FileAsset
from src.files.schemas import FileLink
from src.files.utils import clean_filename
from src.models import generate_id
from src.projects.constants import ProjectKit, ProjectMessage
from src.projects.schemas import ProjectFile, ProjectTask
from src.projects.utils import can_run, find_locked, read_kit
from src.rounds.constants import FileType, SubmitAs
from src.storage import client as storage_client
from src.storage import constants as storage_constants
from src.storage.exceptions import StorageError
from src.work_tasks.constants import MAX_FILES, WorkTaskMessage
from src.work_tasks.exceptions import (
    NotAWorkTaskError,
    TooManyFilesError,
    WorkFileNotAcceptedError,
    WorkFileTooLargeError,
)
from src.work_tasks.models import WorkFile, WorkSubmission
from src.work_tasks.schemas import (
    CodeAnswer,
    CodeTask,
    WorkFileRead,
    WorkRead,
    WorkSave,
    WorkTaskRead,
)
from src.work_tasks.utils import (
    find_extension,
    list_code_answers,
    list_extensions,
    read_text,
)

logger = logging.getLogger(__name__)

# For other modules


async def load_work(
    session: AsyncSession, attempt_ids: Collection[str]
) -> dict[str, WorkRead]:
    """What was handed in, by attempt. Every given attempt is in the answer."""
    submissions = {
        row.attempt_id: row
        for row in await session.scalars(
            select(WorkSubmission).where(
                WorkSubmission.attempt_id.in_(attempt_ids),
                WorkSubmission.deleted_at.is_(None),
            )
        )
    }
    files: dict[str, list[WorkFileRead]] = {}
    for attempt_id, file in await session.execute(
        select(WorkFile.attempt_id, FileAsset)
        .join(FileAsset, FileAsset.id == WorkFile.file_id)
        .where(
            WorkFile.attempt_id.in_(attempt_ids),
            WorkFile.deleted_at.is_(None),
            FileAsset.deleted_at.is_(None),
        )
        .order_by(WorkFile.created_at, WorkFile.id)
    ):
        files.setdefault(attempt_id, []).append(_read_file(file))
    result = {}
    for attempt_id in attempt_ids:
        saved = submissions.get(attempt_id)
        result[attempt_id] = WorkRead(
            text=saved.body if saved else "",
            link=saved.link if saved else "",
            code_answers=[
                CodeAnswer.model_construct(**row) for row in list_code_answers(saved)
            ]
            if saved
            else [],
            files=files.get(attempt_id, []),
            project_files=[
                ProjectFile.model_construct(**row)
                for row in (saved.project_files if saved else None) or []
            ],
            saved_at=saved.saved_at if saved else None,
        )
    return result


def _read_file(file: FileAsset) -> WorkFileRead:
    return WorkFileRead(
        id=file.id, filename=file.filename, mime_type=file.mime_type, size=file.size
    )


# For the candidate


async def load_running(
    session: AsyncSession, candidate: CandidateContext, attempt_id: str
) -> tuple[Attempt, CampaignStep]:
    """Lock a work task that can still change."""
    attempt, step = await attempt_service.get_own_attempt(
        session, candidate, attempt_id, for_update=True
    )
    if step.kind != StepKind.WORK_TASK:
        raise NotAWorkTaskError
    if attempt.state == AttemptState.SUBMITTED:
        raise AttemptFinishedError
    # After the lock, because waiting for it can take until the deadline
    if attempt_service.is_time_up(attempt, datetime.now(UTC)):
        raise TimeUpError
    return attempt, step


async def get_own_attempt_id(
    session: AsyncSession, candidate: CandidateContext, attempt_id: str
) -> str:
    """Also after submitting. Raises when it is not a work task of this person."""
    attempt, step = await attempt_service.get_own_attempt(
        session, candidate, attempt_id
    )
    if step.kind != StepKind.WORK_TASK:
        raise NotAWorkTaskError
    return attempt.id


async def read_work_task(
    session: AsyncSession, candidate: CandidateContext, attempt_id: str
) -> WorkTaskRead:
    attempt, step = await attempt_service.get_own_attempt(
        session, candidate, attempt_id
    )
    if step.kind != StepKind.WORK_TASK:
        raise NotAWorkTaskError
    is_finished = attempt.state == AttemptState.SUBMITTED
    file_types = _accepted_types(step)
    return WorkTaskRead(
        attempt_id=attempt.id,
        state=AttemptState(attempt.state),
        brief="" if is_finished else step.content.get("brief", ""),
        submit_as=[SubmitAs(value) for value in step.content.get("submit_as", [])],
        file_types=file_types,
        accepted_extensions=list_extensions(file_types),
        code_tasks=[] if is_finished else _list_code_tasks(step),
        project=None if is_finished else _read_project(step),
        attachments=[]
        if is_finished
        else [
            WorkFileRead.model_validate(row)
            for row in step.content.get("attachments", [])
        ],
        work=(await load_work(session, [attempt.id]))[attempt.id],
        server_now=datetime.now(UTC),
        deadline_at=attempt.deadline_at,
    )


async def create_attachment_link(
    session: AsyncSession, candidate: CandidateContext, attempt_id: str, file_id: str
) -> FileLink:
    """A download link for a file of HR, while the candidate works on the task."""
    _, step = await load_running(session, candidate, attempt_id)
    # Only a file of this task, never another one of the organisation
    if file_id not in [row["id"] for row in step.content.get("attachments", [])]:
        raise NotFoundError
    files = await file_service.list_task_files(
        session, candidate.organisation.id, [file_id]
    )
    if file_id not in files:
        raise NotFoundError
    file = files[file_id]
    await session.commit()
    return await _create_link(file)


def _list_code_tasks(step: CampaignStep) -> list[CodeTask]:
    """The problems without their hidden tests. One when only the brief describes it."""
    if SubmitAs.CODE not in step.content.get("submit_as", []):
        return []
    return [
        CodeTask(
            problem=number,
            title=problem.get("title", ""),
            description=problem.get("description", ""),
            languages=(languages := list_languages(problem)),
            can_run=[language for language in languages if can_run_code(language)],
            starter=problem.get("starter") or {},
            sample_tests=problem.get("sample_tests") or [],
        )
        for number, problem in enumerate(list_problems(step.content) or [{}], start=1)
    ]


def _read_project(step: CampaignStep) -> ProjectTask | None:
    """Without the hidden tests and the solution."""
    project = step.content.get("project")
    if not project or SubmitAs.PROJECT not in step.content.get("submit_as", []):
        return None
    return ProjectTask(
        kit=read_kit(ProjectKit(project["kit"])),
        starter_files=project["starter_files"],
        can_run=can_run(),
    )


def _accepted_types(step: CampaignStep) -> list[FileType]:
    if SubmitAs.FILE not in step.content.get("submit_as", []):
        return []
    # HR did not limit the types
    return [FileType(value) for value in step.content.get("file_types", [])] or list(
        FileType
    )


async def save_work(
    session: AsyncSession, candidate: CandidateContext, attempt_id: str, data: WorkSave
) -> datetime:
    """Replace what was written. Commits."""
    attempt, step = await load_running(session, candidate, attempt_id)
    accepted = step.content.get("submit_as", [])
    for name, value in (
        (SubmitAs.TEXT, data.text),
        (SubmitAs.LINK, data.link),
    ):
        if value.strip() and name not in accepted:
            raise InvalidFieldError(f"body.{name}", WorkTaskMessage.NOT_ACCEPTED)
    code_answers = []
    for index, answer in enumerate(data.code_answers):
        if not answer.code.strip():
            continue
        field = f"body.code_answers.{index}"
        if SubmitAs.CODE not in accepted:
            raise InvalidFieldError(f"{field}.code", WorkTaskMessage.NOT_ACCEPTED)
        problem = find_problem(step.content, answer.problem)
        if problem is None:
            raise InvalidFieldError(f"{field}.problem", WorkTaskMessage.PROBLEM_UNKNOWN)
        if answer.language not in list_languages(problem):
            raise InvalidFieldError(
                f"{field}.language", WorkTaskMessage.LANGUAGE_NOT_OFFERED
            )
        code_answers.append(answer.model_dump(mode="json"))
    if data.project_files:
        project = step.content.get("project")
        if not project or SubmitAs.PROJECT not in accepted:
            raise InvalidFieldError("body.project_files", WorkTaskMessage.NOT_ACCEPTED)
        locked = find_locked(
            ProjectKit(project["kit"]), [file.path for file in data.project_files]
        )
        if locked:
            raise InvalidFieldError(
                "body.project_files", ProjectMessage.LOCKED.format(path=locked)
            )
    now = datetime.now(UTC)
    values = {
        "body": data.text,
        "link": data.link,
        # Of an older row, from when a task had one problem
        "language": "",
        "code": "",
        "code_answers": code_answers or None,
        "project_files": [file.model_dump() for file in data.project_files] or None,
        "saved_at": now,
    }
    await session.execute(
        insert(WorkSubmission)
        .values(id=generate_id(), attempt_id=attempt.id, **values)
        .on_conflict_do_update(
            index_elements=["attempt_id"],
            index_where=WorkSubmission.deleted_at.is_(None),
            set_={**values, "updated_at": now},
        )
    )
    await session.commit()
    return now


async def _check_room(session: AsyncSession, attempt_id: str) -> None:
    files = await session.scalars(
        select(WorkFile.id).where(
            WorkFile.attempt_id == attempt_id, WorkFile.deleted_at.is_(None)
        )
    )
    if len(files.all()) >= MAX_FILES:
        raise TooManyFilesError


async def add_file(
    session: AsyncSession,
    candidate: CandidateContext,
    attempt_id: str,
    *,
    filename: str,
    content: bytes,
) -> WorkFileRead:
    """Store one file. Commits, so no transaction is open during the upload."""
    attempt, step = await load_running(session, candidate, attempt_id)
    types = _accepted_types(step)
    if not types:
        raise InvalidFieldError("body.file", WorkTaskMessage.NOT_ACCEPTED)
    if len(content) > MAX_FILE_SIZE:
        raise WorkFileTooLargeError
    extension = await asyncio.to_thread(find_extension, filename, content, types)
    if extension is None:
        raise WorkFileNotAcceptedError(list_extensions(types))
    await _check_room(session, attempt.id)

    organisation_id = candidate.organisation.id
    file_id = generate_id()
    kind = FileKind.SUBMISSION
    file = FileAsset(
        id=file_id,
        organisation_id=organisation_id,
        kind=kind,
        # Only IDs, because a file name can hold a candidate's name
        storage_key=f"organisations/{organisation_id}/{kind}/{file_id}{extension}",
        filename=clean_filename(filename, extension),
        mime_type=WORK_MIME_TYPES[extension],
        size=len(content),
    )
    file.mark_created(None)
    await session.commit()

    text = await asyncio.to_thread(read_text, content, extension)
    await storage_client.upload(file.storage_key, content, file.mime_type)
    try:
        # Again: the time may be over, or the person's data deleted, in the meantime
        await load_running(session, candidate, attempt_id)
        await _check_room(session, attempt_id)
        session.add(file)
        await session.flush()
        row = WorkFile(attempt_id=attempt_id, file_id=file.id, text_content=text)
        row.mark_created(None)
        session.add(row)
        await session.flush()
    except Exception:
        await remove_stored(file.storage_key)
        raise
    # Outside the try: if only the commit's answer is lost, the record may be saved
    await session.commit()
    return _read_file(file)


async def remove_stored(storage_key: str) -> bool:
    try:
        await storage_client.delete(storage_key)
    except StorageError:
        # The key holds only IDs
        logger.warning("A removed file is still stored: %s", storage_key)
        return False
    return True


async def remove_file(
    session: AsyncSession, candidate: CandidateContext, attempt_id: str, file_id: str
) -> None:
    """Commits, and then removes the stored file."""
    attempt, _ = await load_running(session, candidate, attempt_id)
    row = (
        await session.execute(
            select(WorkFile, FileAsset)
            .join(FileAsset, FileAsset.id == WorkFile.file_id)
            .where(
                WorkFile.attempt_id == attempt.id,
                WorkFile.file_id == file_id,
                WorkFile.deleted_at.is_(None),
            )
        )
    ).one_or_none()
    if row is None:
        raise NotFoundError
    link, file = row
    link.text_content = ""
    link.mark_deleted(None)
    file.mark_deleted(None)
    storage_key = file.storage_key
    await session.commit()
    await remove_stored(storage_key)


# For the team


async def create_file_link(
    session: AsyncSession, context: AuthContext, application_id: str, file_id: str
) -> FileLink:
    """A download link for everyone who may read the answers of this candidate."""
    await candidate_service.get_application(session, context, application_id)
    file = await session.scalar(
        select(FileAsset)
        .join(WorkFile, WorkFile.file_id == FileAsset.id)
        .join(Attempt, Attempt.id == WorkFile.attempt_id)
        .where(
            FileAsset.id == file_id,
            FileAsset.organisation_id == context.organisation_id,
            FileAsset.deleted_at.is_(None),
            WorkFile.deleted_at.is_(None),
            Attempt.application_id == application_id,
            Attempt.deleted_at.is_(None),
        )
    )
    if file is None:
        raise NotFoundError
    await session.commit()
    return await _create_link(file)


async def _create_link(file: FileAsset) -> FileLink:
    expires_at = datetime.now(UTC) + storage_constants.LINK_LIFETIME
    url = await storage_client.create_link(
        file.storage_key, filename=file.filename, mime_type=file.mime_type
    )
    return FileLink(url=url, expires_at=expires_at)
