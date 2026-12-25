"""The only place that calls Backblaze B2, through its S3-compatible API."""

import asyncio
import logging
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import quote

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from src.storage.config import storage_settings
from src.storage.constants import (
    CONNECT_TIMEOUT_SECONDS,
    LINK_LIFETIME,
    MAX_ATTEMPTS,
    READ_TIMEOUT_SECONDS,
    StorageErrorCode,
)
from src.storage.exceptions import StorageError

logger = logging.getLogger(__name__)

MISSING_FILE_CODES = {"NoSuchKey", "404"}


@lru_cache
def _get_client() -> Any:
    if not storage_settings.is_configured:
        raise StorageError(StorageErrorCode.NOT_CONFIGURED, can_retry=False)
    # Its own session, because the shared default one is not safe between threads
    return boto3.session.Session().client(
        "s3",
        endpoint_url=storage_settings.B2_ENDPOINT,
        region_name=storage_settings.B2_REGION,
        aws_access_key_id=storage_settings.B2_KEY_ID,
        aws_secret_access_key=storage_settings.B2_APPLICATION_KEY.get_secret_value(),
        config=Config(
            signature_version="s3v4",
            connect_timeout=CONNECT_TIMEOUT_SECONDS,
            read_timeout=READ_TIMEOUT_SECONDS,
            retries={"mode": "standard", "total_max_attempts": MAX_ATTEMPTS},
            # Backblaze refuses the checksum headers that boto3 adds by default
            request_checksum_calculation="when_required",
            response_checksum_validation="when_required",
        ),
    )


async def _run[T](action: Callable[[Any], T]) -> T:
    """Run a blocking boto3 call in a thread and translate its errors."""
    try:
        return await asyncio.to_thread(lambda: action(_get_client()))
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "")
        logger.warning("Backblaze refused a request: %s", code)
        if code in MISSING_FILE_CODES:
            raise StorageError(StorageErrorCode.FILE_MISSING, can_retry=False) from exc
        raise StorageError(StorageErrorCode.FAILED, can_retry=True) from exc
    except (BotoCoreError, ValueError) as exc:
        # ValueError: the endpoint in the settings is not a valid address
        logger.warning("Backblaze could not be reached: %s", type(exc).__name__)
        raise StorageError(StorageErrorCode.FAILED, can_retry=True) from exc


async def upload(key: str, content: bytes, mime_type: str) -> None:
    await _run(
        lambda client: client.put_object(
            Bucket=storage_settings.B2_BUCKET,
            Key=key,
            Body=content,
            ContentType=mime_type,
        )
    )


async def download(key: str) -> bytes:
    return await _run(
        lambda client: client.get_object(Bucket=storage_settings.B2_BUCKET, Key=key)[
            "Body"
        ].read()
    )


async def download_to(key: str, path: Path) -> None:
    """For large files, which must not be held in memory."""
    await _run(
        lambda client: client.download_file(
            storage_settings.B2_BUCKET, key, str(path)
        )
    )


async def upload_from(key: str, path: Path, mime_type: str) -> None:
    await _run(
        lambda client: client.upload_file(
            str(path),
            storage_settings.B2_BUCKET,
            key,
            ExtraArgs={"ContentType": mime_type},
        )
    )


async def delete(key: str) -> None:
    await _run(
        lambda client: client.delete_object(Bucket=storage_settings.B2_BUCKET, Key=key)
    )


async def create_pdf_preview_link(key: str, *, filename: str) -> str:
    """Make a link that shows a PDF in the browser, and stops working after
    LINK_LIFETIME. Only for PDFs: the type is fixed, so no file opens as a page."""
    return await _run(
        lambda client: client.generate_presigned_url(
            "get_object",
            Params={
                "Bucket": storage_settings.B2_BUCKET,
                "Key": key,
                "ResponseContentDisposition": (
                    f"inline; filename*=UTF-8''{quote(filename, safe='')}"
                ),
                "ResponseContentType": "application/pdf",
            },
            ExpiresIn=int(LINK_LIFETIME.total_seconds()),
        )
    )


async def create_media_link(key: str, *, mime_type: str) -> str:
    """Make a link that a player can use, and that stops after LINK_LIFETIME. Only for
    recordings we made ourselves: the type is fixed, so no file opens as a page."""
    return await _run(
        lambda client: client.generate_presigned_url(
            "get_object",
            Params={
                "Bucket": storage_settings.B2_BUCKET,
                "Key": key,
                "ResponseContentDisposition": "inline",
                "ResponseContentType": mime_type,
            },
            ExpiresIn=int(LINK_LIFETIME.total_seconds()),
        )
    )


async def create_link(key: str, *, filename: str, mime_type: str) -> str:
    """Make a download link that stops working after LINK_LIFETIME."""
    return await _run(
        lambda client: client.generate_presigned_url(
            "get_object",
            Params={
                "Bucket": storage_settings.B2_BUCKET,
                "Key": key,
                # Always a download, so a file never opens as a page
                "ResponseContentDisposition": (
                    f"attachment; filename*=UTF-8''{quote(filename, safe='')}"
                ),
                "ResponseContentType": mime_type,
            },
            ExpiresIn=int(LINK_LIFETIME.total_seconds()),
        )
    )
