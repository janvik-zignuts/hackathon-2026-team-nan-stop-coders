"""Slow work on recordings. It runs in the worker, never in the API or the agent."""

import asyncio
import contextlib
import logging
import tempfile
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import select

from src.background_jobs.exceptions import JobFailedError
from src.background_jobs.models import BackgroundJob
from src.background_jobs.service import add_job
from src.database import async_session_factory
from src.deepgram import client as deepgram_client
from src.deepgram.exceptions import DeepgramError
from src.exceptions import AppError
from src.livekit import client as livekit_client
from src.models import generate_id
from src.recordings import service
from src.recordings.config import recording_settings
from src.recordings.constants import (
    ANALYSE_JOB,
    FFMPEG_TIMEOUT,
    MIME_TYPES,
    OPEN_STATUSES,
    RECORDING_SUBJECT,
    STATE_CHECK_AFTER,
    SWEEP_BATCH,
    ProcessingStatus,
    RecordingErrorCode,
    RecordingStatus,
    SpeakerAnalysisStatus,
)
from src.recordings.models import InterviewRecording
from src.recordings.utils import Span, find_other_voices
from src.storage import client as storage_client
from src.storage.exceptions import StorageError
from src.voice_interviews.models import InterviewEvent, TranscriptLine, VoiceSession

logger = logging.getLogger(__name__)


async def _load(recording_id: str) -> InterviewRecording | None:
    async with async_session_factory() as session:
        return await session.scalar(
            select(InterviewRecording).where(
                InterviewRecording.id == recording_id,
                InterviewRecording.deleted_at.is_(None),
            )
        )


async def stop_recording(job: BackgroundJob) -> None:
    recording = await _load(job.subject_id)
    if recording is None or recording.status not in OPEN_STATUSES:
        return
    if recording.provider_id is None:
        # The start has not answered yet
        raise JobFailedError("recording_not_started", can_retry=True)
    try:
        await livekit_client.stop_recording(recording.provider_id)
    except AppError as exc:
        # It may have ended by itself, together with its room. Then the report says so
        report = await _ask_provider(recording.provider_id)
        if report is None:
            raise JobFailedError("recording_not_stopped", can_retry=True) from exc


async def _ask_provider(provider_id: str) -> object | None:
    """Fetch the state from LiveKit and save it, as if its webhook had come."""
    try:
        report = await livekit_client.get_recording(provider_id)
    except AppError:
        return None
    if report is not None:
        async with async_session_factory() as session:
            await service.apply_report(session, report)
    return report


async def check_open_recordings() -> None:
    """Notice recordings whose webhook never came."""
    async with async_session_factory() as session:
        rows = await session.execute(
            select(InterviewRecording.id, InterviewRecording.provider_id)
            .join(VoiceSession, VoiceSession.id == InterviewRecording.session_id)
            .where(
                InterviewRecording.status.in_(OPEN_STATUSES),
                InterviewRecording.updated_at < datetime.now(UTC) - STATE_CHECK_AFTER,
                InterviewRecording.deleted_at.is_(None),
                # While the interview runs, an active recording needs no check
                VoiceSession.ended_at.is_not(None),
            )
            .order_by(InterviewRecording.updated_at)
            .limit(SWEEP_BATCH)
        )
        waiting = [(row[0], row[1]) for row in rows]
    for recording_id, provider_id in waiting:
        if provider_id is not None:
            await _ask_provider(provider_id)
            continue
        async with async_session_factory() as session:
            recording = await session.get(
                InterviewRecording, recording_id, with_for_update=True
            )
            if recording is not None and recording.provider_id is None:
                service.fail_recording(
                    recording,
                    RecordingErrorCode.START_FAILED,
                    await service.find_retention_days(session, recording.session_id),
                )
            await session.commit()


# Making the file smaller


async def process_recording(job: BackgroundJob) -> None:
    """Compress the file and store the result. The original goes only after that."""
    recording = await _load(job.subject_id)
    if (
        recording is None
        or recording.status != RecordingStatus.COMPLETE
        or recording.processing_status != ProcessingStatus.WAITING
    ):
        return
    original_key = recording.original_key
    final_key = original_key.replace(".original.", ".")
    # The last try keeps the original, so a recording never stays unplayable
    error_code: str | None = RecordingErrorCode.COMPRESSION_FAILED
    size: int | None = None
    if job.attempts < job.max_attempts:
        started = time.monotonic()
        # Deleted at the end, whatever happens
        with tempfile.TemporaryDirectory(prefix="verviq-recording-") as folder:
            source = Path(folder) / f"in.{recording.file_format}"
            target = Path(folder) / f"out.{recording.file_format}"
            await storage_client.download_to(original_key, source)
            # What the job has left, without the time to upload and save
            limit_s = FFMPEG_TIMEOUT.total_seconds() - (time.monotonic() - started)
            error_code = await _compress(source, target, recording.mode, limit_s)
            if error_code is None:
                size = target.stat().st_size
                await storage_client.upload_from(
                    final_key, target, MIME_TYPES[recording.file_format]
                )

    has_smaller = error_code is None
    async with async_session_factory() as session:
        saved = await session.get(
            InterviewRecording, job.subject_id, with_for_update=True
        )
        if saved is None or saved.processing_status != ProcessingStatus.WAITING:
            # The person's data was deleted in the meantime
            await session.commit()
            if has_smaller:
                await _delete_quietly(final_key)
            return
        saved.storage_key = final_key if has_smaller else original_key
        saved.size = size if has_smaller else saved.original_size
        saved.processing_status = (
            ProcessingStatus.READY if has_smaller else ProcessingStatus.ORIGINAL
        )
        saved.error_code = error_code or saved.error_code
        saved.mark_updated(None)
        if recording_settings.SPEAKER_ANALYSIS != "off" and job.organisation_id:
            saved.speaker_analysis = SpeakerAnalysisStatus.WAITING
            await add_job(
                session,
                kind=ANALYSE_JOB,
                subject_type=RECORDING_SUBJECT,
                subject_id=saved.id,
                organisation_id=job.organisation_id,
                actor_id=None,
            )
        await session.commit()
    if has_smaller:
        await _delete_quietly(original_key)


async def _compress(
    source: Path, target: Path, mode: str, limit_s: float
) -> str | None:
    """Run FFmpeg as its own process. Returns an error code, or None."""
    sound = ["-c:a", "libopus", "-ac", "1", "-application", "voip"]
    sound += ["-b:a", f"{recording_settings.RECORDING_AUDIO_KBPS}k"]
    if mode == "video":
        height = recording_settings.RECORDING_VIDEO_HEIGHT
        rate = recording_settings.RECORDING_VIDEO_KBPS
        options = ["-vf", f"scale=-2:'min({height},ih)'", "-c:v", "libx264"]
        options += ["-preset", "veryfast", "-crf", "28"]
        options += ["-maxrate", f"{rate}k", "-bufsize", f"{rate * 2}k"]
        options += ["-c:a", "aac", "-b:a", "64k", "-movflags", "+faststart"]
    else:
        options = ["-vn", *sound]
    try:
        process = await asyncio.create_subprocess_exec(
            recording_settings.FFMPEG_PATH,
            *("-nostdin", "-hide_banner", "-loglevel", "error", "-y"),
            *("-i", str(source)),
            *options,
            str(target),
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )
    except OSError:
        logger.error("FFmpeg could not be started, so the original file is kept")
        return RecordingErrorCode.FFMPEG_MISSING
    try:
        async with asyncio.timeout(limit_s):
            code = await process.wait()
    except TimeoutError:
        code = -1
    finally:
        if process.returncode is None:
            with contextlib.suppress(ProcessLookupError):
                process.kill()
            await process.wait()
    has_file = await asyncio.to_thread(_has_content, target)
    return None if code == 0 and has_file else RecordingErrorCode.COMPRESSION_FAILED


def _has_content(path: Path) -> bool:
    return path.exists() and path.stat().st_size > 0


async def _delete_quietly(key: str) -> bool:
    try:
        await storage_client.delete(key)
    except StorageError:
        # The key holds only IDs
        logger.warning("A recording file is still stored: %s", key)
        return False
    return True


# Looking for a second voice


async def analyse_speakers(job: BackgroundJob) -> None:
    """Leave a note for a person when another voice was heard. It never scores."""
    recording = await _load(job.subject_id)
    if (
        recording is None
        or recording.storage_key is None
        or recording.speaker_analysis != SpeakerAnalysisStatus.WAITING
    ):
        return
    if recording.started_at is None:
        await _finish_analysis(recording.id, SpeakerAnalysisStatus.FAILED, [])
        return
    started_at = recording.started_at
    async with async_session_factory() as session:
        lines = (
            await session.scalars(
                select(TranscriptLine).where(
                    TranscriptLine.session_id == recording.session_id,
                    TranscriptLine.deleted_at.is_(None),
                )
            )
        ).all()

    def to_span(line: TranscriptLine) -> Span:
        return Span(
            (line.started_at - started_at).total_seconds(),
            (line.ended_at - started_at).total_seconds(),
        )

    url = await storage_client.create_media_link(
        recording.storage_key, mime_type=MIME_TYPES[recording.file_format]
    )
    try:
        words = await deepgram_client.find_speakers(url)
    except DeepgramError as exc:
        if not exc.can_retry:
            await _finish_analysis(recording.id, SpeakerAnalysisStatus.FAILED, [])
        raise
    voices = find_other_voices(
        words,
        candidate=[to_span(line) for line in lines if line.speaker == "candidate"],
        agents=[to_span(line) for line in lines if line.speaker == "agent"],
    )
    events = [
        InterviewEvent(
            id=generate_id(),
            session_id=recording.session_id,
            type="integrity",
            category="possible_other_voice",
            detail=(
                f"Another voice for about {voice.seconds:g} seconds, in {voice.times} "
                "answers. This can also be the same person further from the "
                "microphone. Please listen before you conclude anything."
            ),
            happened_at=started_at + timedelta(seconds=voice.first_at),
            confidence=voice.confidence,
        )
        for voice in voices
    ]
    await _finish_analysis(recording.id, SpeakerAnalysisStatus.READY, events)


async def _finish_analysis(
    recording_id: str, status: SpeakerAnalysisStatus, events: list[InterviewEvent]
) -> None:
    async with async_session_factory() as session:
        saved = await session.get(
            InterviewRecording, recording_id, with_for_update=True
        )
        if (
            saved is not None
            and saved.deleted_at is None
            and saved.speaker_analysis == SpeakerAnalysisStatus.WAITING
        ):
            saved.speaker_analysis = status
            saved.mark_updated(None)
            for event in events:
                event.mark_created(None)
            session.add_all(events)
        await session.commit()


# Retention


async def delete_expired_recordings() -> None:
    """Delete files whose time is over, or whose candidate asked for it.

    Deleting a candidate's data sets `expires_at` to that moment.
    """
    async with async_session_factory() as session:
        rows = await session.scalars(
            select(InterviewRecording)
            .where(
                InterviewRecording.expires_at < datetime.now(UTC),
                InterviewRecording.processing_status != ProcessingStatus.DELETED,
                InterviewRecording.status.not_in(OPEN_STATUSES),
            )
            .order_by(InterviewRecording.expires_at)
            .limit(SWEEP_BATCH)
        )
        due = [(row.id, row.original_key, row.storage_key) for row in rows]
    for recording_id, original_key, storage_key in due:
        # Deleting a file that is already gone is not an error in S3 storage
        keys = {original_key, original_key.replace(".original.", "."), storage_key}
        results = [await _delete_quietly(key) for key in keys if key]
        if not all(results):
            continue
        async with async_session_factory() as session:
            saved = await session.get(
                InterviewRecording, recording_id, with_for_update=True
            )
            if saved is not None:
                saved.processing_status = ProcessingStatus.DELETED
                saved.storage_key = None
                saved.mark_updated(None)
            await session.commit()
