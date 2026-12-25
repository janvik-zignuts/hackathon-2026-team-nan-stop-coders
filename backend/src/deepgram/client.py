"""The only place where the backend calls Deepgram. The voice agent has its own plugin."""

import logging

import httpx
from pydantic import ValidationError

from src.deepgram.config import deepgram_settings
from src.deepgram.constants import API_URL, TIMEOUT_SECONDS, DeepgramErrorCode
from src.deepgram.exceptions import DeepgramError
from src.deepgram.schemas import SpokenWord

logger = logging.getLogger(__name__)


async def find_speakers(file_url: str) -> list[SpokenWord]:
    """Tell which voice said each word of a stored recording. Costs money.

    The numbers only tell voices apart inside this file. They identify nobody, and the
    words themselves are thrown away.
    """
    key = deepgram_settings.DEEPGRAM_API_KEY.get_secret_value()
    if not key:
        raise DeepgramError(DeepgramErrorCode.NOT_CONFIGURED, can_retry=False)
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as http:
            response = await http.post(
                f"{API_URL}/listen",
                params={
                    "model": deepgram_settings.DEEPGRAM_DIARIZATION_MODEL,
                    "language": "en",
                    "diarize": "true",
                },
                headers={"Authorization": f"Token {key}"},
                json={"url": file_url},
            )
    except httpx.HTTPError as exc:
        logger.warning("Deepgram failed: %s", type(exc).__name__)
        raise DeepgramError(DeepgramErrorCode.FAILED, can_retry=True) from exc
    if not response.is_success:
        logger.warning("Deepgram answered %s", response.status_code)
        can_retry = response.status_code == 429 or response.is_server_error
        code = DeepgramErrorCode.FAILED if can_retry else DeepgramErrorCode.REFUSED
        raise DeepgramError(code, can_retry=can_retry)
    try:
        channel = response.json()["results"]["channels"][0]
        words = channel["alternatives"][0]["words"]
        return [SpokenWord.model_validate(word) for word in words]
    except (KeyError, IndexError, TypeError, ValueError, ValidationError) as exc:
        raise DeepgramError(DeepgramErrorCode.FAILED, can_retry=False) from exc
