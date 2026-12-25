import asyncio
import logging
from collections.abc import Collection
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.audit import service as audit_service
from src.auth.service import AuthContext
from src.exceptions import NotFoundError, PermissionDeniedError
from src.files.constants import (
    MAX_FILE_SIZE,
    READ_PERMISSIONS,
    UPLOAD_PERMISSIONS,
    WORK_MIME_TYPES,
    AuditAction,
    FileKind,
)
from src.files.exceptions import (
    FileNotSupportedError,
    FileTooLargeError,
    TaskFileNotSupportedError,
)
from src.files.models import FileAsset
from src.files.schemas import FileLink
from src.files.utils import (
    clean_filename,
    detect_extension,
    detect_work_extension,
)
from src.models import generate_id
from src.storage import client as storage_client
from src.storage import constants as storage_constants
from src.storage.exceptions import StorageError

logger = logging.getLogger(__name__)


async def upload_file(
    session: AsyncSession,
    context: AuthContext,
    *,
    kind: FileKind,
    filename: str,
    content: bytes,
) -> FileAsset:
    organisation_id = context.organisation_id
    if UPLOAD_PERMISSIONS[kind].isdisjoint(context.permissions):
        raise PermissionDeniedError
    if len(content) > MAX_FILE_SIZE:
        raise FileTooLargeError
    is_task_file = kind == FileKind.TASK_FILE
    detect = detect_work_extension if is_task_file else detect_extension
    extension = await asyncio.to_thread(detect, filename, content)
    if extension is None:
        raise TaskFileNotSupportedError if is_task_file else FileNotSupportedError

    file_id = generate_id()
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
    file.mark_created(context.user.id)

    # Ends the transaction of the permission check, so none is open during the upload
    await session.commit()
    await storage_client.upload(file.storage_key, content, file.mime_type)
    try:
        session.add(file)
        audit_service.record_event(
            session,
            action=AuditAction.FILE_UPLOADED,
            entity_type=file.__tablename__,
            entity_id=file.id,
            organisation_id=organisation_id,
            actor_id=context.user.id,
            actor_label=context.user.name,
            after={"kind": kind, "size": file.size},
        )
        await session.flush()
    except Exception:
        await _remove_stored(file)
        raise
    # Outside the try: if only the commit's answer is lost, the record may be saved
    await session.commit()
    return file


async def _remove_stored(file: FileAsset) -> None:
    """Remove a stored file whose record was not saved, so nothing is left behind."""
    try:
        await storage_client.delete(file.storage_key)
    except StorageError:
        logger.warning("A stored file has no record: %s", file.storage_key)


async def get_file(
    session: AsyncSession, organisation_id: str, file_id: str
) -> FileAsset:
    """Find a file of this organisation. Other modules use it to check a file ID."""
    file = await session.scalar(
        select(FileAsset).where(
            FileAsset.id == file_id,
            FileAsset.organisation_id == organisation_id,
            FileAsset.deleted_at.is_(None),
        )
    )
    if file is None:
        raise NotFoundError
    return file


async def list_task_files(
    session: AsyncSession, organisation_id: str, file_ids: Collection[str]
) -> dict[str, FileAsset]:
    """The files that HR may give to candidates, by ID. Unknown ones are left out."""
    rows = await session.scalars(
        select(FileAsset).where(
            FileAsset.id.in_(file_ids),
            FileAsset.organisation_id == organisation_id,
            FileAsset.kind == FileKind.TASK_FILE,
            FileAsset.deleted_at.is_(None),
        )
    )
    return {row.id: row for row in rows}


async def create_link(
    session: AsyncSession, context: AuthContext, file_id: str
) -> FileLink:
    file = await get_file(session, context.organisation_id, file_id)
    if READ_PERMISSIONS[FileKind(file.kind)] not in context.permissions:
        raise PermissionDeniedError
    await session.commit()
    expires_at = datetime.now(UTC) + storage_constants.LINK_LIFETIME
    url = await storage_client.create_link(
        file.storage_key, filename=file.filename, mime_type=file.mime_type
    )
    return FileLink(url=url, expires_at=expires_at)
