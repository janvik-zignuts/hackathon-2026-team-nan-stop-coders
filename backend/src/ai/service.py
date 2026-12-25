import json
import logging
import time
from collections.abc import Callable, Mapping, Sequence

from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError

from src.ai import client
from src.ai.config import ai_settings
from src.ai.constants import (
    CONTENT_RULE,
    CORRECTION_RULE,
    MAX_CORRECTIONS,
    PROVIDER,
    AIErrorCode,
    UsageStatus,
)
from src.ai.exceptions import AIError
from src.ai.models import AIUsageEvent
from src.database import async_session_factory

logger = logging.getLogger(__name__)


async def generate[T: BaseModel](
    output_type: type[T],
    *,
    instructions: str,
    content: str,
    feature: str,
    prompt_version: str,
    organisation_id: str | None,
    model: str | None = None,
    file: client.InputFile | None = None,
    pictures: Sequence[client.InputFile] = (),
) -> T:
    """Ask the AI for an answer in a fixed shape, and record what the call used.

    Call it from a background job, with no database session open. Text from users and
    files goes in `content`, never in `instructions`. `model` defaults to
    OPEN_AI_MODEL; `file` is only for a file with no readable text, and
    `pictures` are shown to the AI in this order. Raises AIError.
    """
    model = model or ai_settings.OPEN_AI_MODEL
    event = AIUsageEvent(
        organisation_id=organisation_id,
        feature=feature,
        provider=PROVIDER,
        model=model,
        prompt_version=prompt_version,
        status=UsageStatus.FAILED,
    )
    started = time.monotonic()
    try:
        answer = await client.generate(
            output_type,
            model=model,
            instructions=f"{instructions}\n\n{CONTENT_RULE}",
            content=content,
            file=file,
            pictures=pictures,
        )
        event.input_units = answer.input_tokens
        event.output_units = answer.output_tokens
        if answer.output is None:
            raise AIError(AIErrorCode.DECLINED, can_retry=False)
        event.status = UsageStatus.SUCCESS
        return answer.output
    finally:
        event.latency_ms = round((time.monotonic() - started) * 1000)
        await _save_usage(event)


async def generate_checked[T: BaseModel](
    output_type: type[T],
    *,
    find_problems: Callable[[T], list[str]],
    instructions: str,
    content: Mapping[str, object],
    feature: str,
    prompt_version: str,
    organisation_id: str | None,
) -> T:
    """Ask again when code finds problems in the answer, up to MAX_CORRECTIONS times.

    The last answer is returned even when it still has problems, so the caller must
    handle those. Raises AIError.
    """
    problems: list[str] = []
    for attempt in range(MAX_CORRECTIONS + 1):
        # In the content and not the instructions, because it can repeat outside text
        message = {**content, "problems_to_fix": problems} if problems else content
        answer = await generate(
            output_type,
            instructions=f"{instructions}\n\n{CORRECTION_RULE}",
            # JSON marks where each text starts and ends, whatever it contains
            content=json.dumps(message, ensure_ascii=False),
            feature=feature,
            prompt_version=prompt_version,
            organisation_id=organisation_id,
        )
        problems = find_problems(answer)
        if not problems:
            break
        logger.info("%s: try %s had %s problems", feature, attempt + 1, len(problems))
    return answer


async def _save_usage(event: AIUsageEvent) -> None:
    try:
        async with async_session_factory() as session:
            session.add(event)
            await session.commit()
    except (SQLAlchemyError, OSError) as exc:
        # The answer is already paid for, so it is not thrown away for this
        logger.error("AI usage was not saved: %s", type(exc).__name__)
