"""Background jobs about candidates. The worker calls them, so no request waits."""

import asyncio
import contextlib
import logging
from dataclasses import dataclass
from typing import Any

from sqlalchemy import exists, select, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.exc import SQLAlchemyError

from src.ai import service as ai_service
from src.ai.config import ai_settings
from src.background_jobs.exceptions import JobFailedError
from src.background_jobs.models import BackgroundJob
from src.campaigns import service as campaign_service
from src.candidates.constants import (
    MAX_AI_CHARACTERS,
    RESUME_MATCH_FEATURE,
    RESUME_MATCH_INSTRUCTIONS,
    RESUME_MATCH_PROMPT_VERSION,
    RESUME_REPLACED_CODE,
    MatchStatus,
    Stage,
)
from src.candidates.models import Application, Candidate, Resume
from src.candidates.schemas import ResumeMatchAnswer
from src.candidates.utils import (
    SkillToMatch,
    calculate_match_score,
    check_quotes,
    extract_text,
    match_words,
    remove_personal_details,
)
from src.database import async_session_factory
from src.files.models import FileAsset
from src.interviews import service as interview_service
from src.jobs import service as job_service
from src.storage import client as storage_client

logger = logging.getLogger(__name__)

# How often one job starts again because a newer file replaced the one it was reading
MAX_FILES_PER_JOB = 3


@dataclass
class ResumeToMatch:
    file_id: str
    storage_key: str
    extension: str
    text: str
    names: list[str]
    email: str
    phone: str
    skills: list[SkillToMatch]


async def match_resume(job: BackgroundJob) -> None:
    """Read a resume and look for a line that shows each skill.

    A file without text is not a failure: the resume becomes `unreadable`.
    """
    try:
        for _ in range(MAX_FILES_PER_JOB):
            resume = await _load(job)
            if resume is None:
                # Deleted, or the person withdrew. Nothing is left to do
                return
            if await _match(job, resume):
                await _prepare_questions(job)
                return
        raise JobFailedError(RESUME_REPLACED_CODE, can_retry=True)
    except (Exception, asyncio.CancelledError) as exc:
        # A timeout arrives as a cancellation, and can be tried again
        can_retry = getattr(exc, "can_retry", True)
        if not can_retry or job.attempts >= job.max_attempts:
            # The job reports the first problem, also when this save fails
            with contextlib.suppress(SQLAlchemyError, OSError):
                await _mark_failed(job)
        raise


async def _prepare_questions(job: BackgroundJob) -> None:
    """A resume that arrives after the interview was offered still gets its questions."""
    async with async_session_factory() as session:
        application = await session.scalar(
            select(Application).where(
                Application.id == job.subject_id,
                Application.organisation_id == job.organisation_id,
                Application.stage == Stage.INTERVIEW,
                Application.deleted_at.is_(None),
            )
        )
        if application is not None:
            await interview_service.queue_resume_questions(
                session, application, job.created_by
            )
            await session.commit()


async def _load(job: BackgroundJob) -> ResumeToMatch | None:
    async with async_session_factory() as session:
        row = (
            await session.execute(
                select(Resume, FileAsset, Application, Candidate)
                .join(FileAsset, FileAsset.id == Resume.file_id)
                .join(Application, Application.id == Resume.application_id)
                .join(Candidate, Candidate.id == Application.candidate_id)
                .where(
                    Application.id == job.subject_id,
                    Application.organisation_id == job.organisation_id,
                    Application.deleted_at.is_(None),
                    Application.withdrawn_at.is_(None),
                    Resume.deleted_at.is_(None),
                    FileAsset.deleted_at.is_(None),
                    Candidate.deleted_at.is_(None),
                )
            )
        ).one_or_none()
        if row is None:
            return None
        resume, file, application, candidate = row
        if application.campaign_job_id is None:
            # Added without a campaign: the job's own skills
            skills = await job_service.list_skills_to_match(
                session, application.organisation_id, application.job_id
            )
        else:
            skills = [
                SkillToMatch(id=skill.id, name=skill.name, weight=skill.weight)
                for skill in await campaign_service.list_job_skills(
                    session, application.campaign_job_id
                )
            ]
        return ResumeToMatch(
            file_id=file.id,
            storage_key=file.storage_key,
            extension=f".{file.storage_key.rsplit('.', 1)[-1]}",
            text=resume.text_content,
            names=[application.name, candidate.name],
            email=candidate.email,
            phone=application.phone,
            skills=skills,
        )


async def _match(job: BackgroundJob, resume: ResumeToMatch) -> bool:
    """Match one file. False when it was replaced or removed in the meantime."""
    text = resume.text
    if not text:
        content = await storage_client.download(resume.storage_key)
        text = await asyncio.to_thread(extract_text, content, resume.extension)
        # Saved before the AI call, so another try does not read the file again
        if text and not await _save(job, resume, text_content=text):
            return False

    cleaned = remove_personal_details(
        text,
        names=resume.names,
        email=resume.email,
        phone=resume.phone,
        skill_names=[skill.name for skill in resume.skills],
    )
    if not cleaned:
        return await _save(job, resume, match_status=MatchStatus.UNREADABLE)

    is_simulated = ai_settings.AI_PROVIDER == "demo"
    if is_simulated:
        items = match_words(resume.skills, cleaned)
    else:
        items = await _ask_ai(job, resume.skills, cleaned)
    return await _save(
        job,
        resume,
        match_status=MatchStatus.READY,
        match_score=calculate_match_score(resume.skills, items),
        match_items=items,
        is_simulated=is_simulated,
    )


async def _ask_ai(
    job: BackgroundJob, skills: list[SkillToMatch], cleaned: str
) -> list[dict[str, Any]]:
    if not skills:
        return []
    resume_text = cleaned[:MAX_AI_CHARACTERS]
    # Numbers and not names, so a skill is never mixed up with a similar one
    numbered = "\n".join(
        f"{number}. {skill.name}" for number, skill in enumerate(skills, start=1)
    )
    answer = await ai_service.generate(
        ResumeMatchAnswer,
        instructions=RESUME_MATCH_INSTRUCTIONS,
        content=(
            f"<skills>\n{numbered}\n</skills>\n\n<resume>\n{resume_text}\n</resume>"
        ),
        feature=RESUME_MATCH_FEATURE,
        prompt_version=RESUME_MATCH_PROMPT_VERSION,
        organisation_id=job.organisation_id,
        model=ai_settings.extraction_model,
    )
    return check_quotes(skills, answer.skills, resume_text)


async def _save(job: BackgroundJob, resume: ResumeToMatch, **values: Any) -> bool:
    """Save only if this file is still the resume, and the person is still there."""
    return await _update_resume(job, Resume.file_id == resume.file_id, **values)


async def _mark_failed(job: BackgroundJob) -> None:
    await _update_resume(
        job,
        Resume.match_status == MatchStatus.WAITING,
        match_status=MatchStatus.FAILED,
    )


async def _update_resume(job: BackgroundJob, condition: Any, **values: Any) -> bool:
    async with async_session_factory() as session:
        result: CursorResult[Any] = await session.execute(  # type: ignore[assignment]
            update(Resume)
            .where(
                Resume.application_id == job.subject_id,
                Resume.deleted_at.is_(None),
                condition,
                exists().where(
                    Application.id == Resume.application_id,
                    Application.organisation_id == job.organisation_id,
                    Application.deleted_at.is_(None),
                    Application.withdrawn_at.is_(None),
                ),
            )
            .values(updated_by=None, **values)
            .execution_options(synchronize_session=False)
        )
        await session.commit()
        return result.rowcount > 0
