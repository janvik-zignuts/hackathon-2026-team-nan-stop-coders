"""Background jobs of people added without a campaign. The worker calls them."""

import asyncio
import contextlib
import logging
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.exc import SQLAlchemyError

from src.ai import client as ai_client
from src.ai import service as ai_service
from src.ai.config import ai_settings
from src.background_jobs.models import BackgroundJob
from src.candidates.constants import MAX_MARKS, MAX_YEAR, MIN_YEAR
from src.candidates.utils import extract_text
from src.database import async_session_factory
from src.direct_candidates.constants import (
    MAX_AI_CHARACTERS,
    READ_RESUME_FEATURE,
    READ_RESUME_INSTRUCTIONS,
    READ_RESUME_PROMPT_VERSION,
    ReadingStatus,
)
from src.direct_candidates.models import ResumeReading
from src.direct_candidates.schemas import ResumeReadResult
from src.direct_candidates.utils import clean_skills, guess_name, read_contacts
from src.files.constants import FileExtension
from src.files.models import FileAsset
from src.storage import client as storage_client

logger = logging.getLogger(__name__)


@dataclass
class _FileToRead:
    storage_key: str
    filename: str
    mime_type: str
    extension: str


async def read_resume(job: BackgroundJob) -> None:
    """Read a resume to fill the form. A file without text becomes `unreadable`.

    Text first. Only a PDF without text (a scanned one) is sent to the AI itself.
    """
    try:
        file = await _load(job)
        if file is None:
            # Deleted, or already read
            return
        content = await storage_client.download(file.storage_key)
        text = await asyncio.to_thread(extract_text, content, file.extension)
        is_simulated = ai_settings.AI_PROVIDER == "demo"
        if is_simulated:
            if not text:
                await _save(job, status=ReadingStatus.UNREADABLE)
                return
            fields = {"name": guess_name(text), **read_contacts(text), "skills": []}
        elif text:
            fields = _merge(await _ask_ai(job, text[:MAX_AI_CHARACTERS], None), text)
        elif file.extension == FileExtension.PDF:
            scanned = ai_client.InputFile(
                filename=file.filename, content_type=file.mime_type, data=content
            )
            fields = _merge(await _ask_ai(job, "", scanned), "")
        else:
            await _save(job, status=ReadingStatus.UNREADABLE)
            return
        await _save(
            job,
            status=ReadingStatus.READY,
            fields=fields,
            text_content=text,
            is_simulated=is_simulated,
        )
    except (Exception, asyncio.CancelledError) as exc:
        # A timeout arrives as a cancellation, and can be tried again
        can_retry = getattr(exc, "can_retry", True)
        if not can_retry or job.attempts >= job.max_attempts:
            with contextlib.suppress(SQLAlchemyError, OSError):
                await _save(job, status=ReadingStatus.FAILED)
        raise


async def _load(job: BackgroundJob) -> _FileToRead | None:
    async with async_session_factory() as session:
        row = (
            await session.execute(
                select(FileAsset.storage_key, FileAsset.filename, FileAsset.mime_type)
                .join(ResumeReading, ResumeReading.file_id == FileAsset.id)
                .where(
                    ResumeReading.id == job.subject_id,
                    ResumeReading.organisation_id == job.organisation_id,
                    ResumeReading.status == ReadingStatus.WAITING,
                    ResumeReading.deleted_at.is_(None),
                    FileAsset.deleted_at.is_(None),
                )
            )
        ).one_or_none()
    if row is None:
        return None
    storage_key, filename, mime_type = row
    return _FileToRead(
        storage_key=storage_key,
        filename=filename,
        mime_type=mime_type,
        extension=f".{storage_key.rsplit('.', 1)[-1]}",
    )


async def _ask_ai(
    job: BackgroundJob, text: str, file: ai_client.InputFile | None
) -> ResumeReadResult:
    return await ai_service.generate(
        ResumeReadResult,
        instructions=READ_RESUME_INSTRUCTIONS,
        content=f"<resume>\n{text}\n</resume>" if text else "Read the attached resume.",
        feature=READ_RESUME_FEATURE,
        prompt_version=READ_RESUME_PROMPT_VERSION,
        organisation_id=job.organisation_id,
        model=ai_settings.extraction_model,
        file=file,
    )


def _merge(answer: ResumeReadResult, text: str) -> dict[str, Any]:
    """The AI's answer, with contacts found in the text where there are any."""
    fields = answer.model_dump()
    years = fields["experience_years"]
    fields["experience_years"] = (
        round(years, 1) if years is not None and 0 <= years <= 60 else None
    )
    fields["skills"] = clean_skills(answer.skills)
    year, marks = fields["graduation_year"], fields["marks_percent"]
    if year is not None and not MIN_YEAR <= year <= MAX_YEAR:
        fields["graduation_year"] = None
    fields["marks_percent"] = (
        round(marks, 2) if marks is not None and 0 <= marks <= MAX_MARKS else None
    )
    if text:
        for name, value in read_contacts(text).items():
            if value:
                fields[name] = value
    return {
        name: " ".join(value.split()) if isinstance(value, str) else value
        for name, value in fields.items()
    }


async def _save(job: BackgroundJob, **values: Any) -> None:
    """Only a reading that is still waiting, so a second run changes nothing."""
    async with async_session_factory() as session:
        await session.execute(
            update(ResumeReading)
            .where(
                ResumeReading.id == job.subject_id,
                ResumeReading.organisation_id == job.organisation_id,
                ResumeReading.status == ReadingStatus.WAITING,
                ResumeReading.deleted_at.is_(None),
            )
            .values(updated_by=None, **values)
            .execution_options(synchronize_session=False)
        )
        await session.commit()
