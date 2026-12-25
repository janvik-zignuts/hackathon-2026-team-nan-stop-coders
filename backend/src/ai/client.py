"""The only place that calls OpenAI."""

import base64
from collections.abc import Sequence
from dataclasses import dataclass
from functools import lru_cache

import openai
from pydantic import BaseModel, ValidationError

from src.ai.config import ai_settings
from src.ai.constants import MAX_OUTPUT_TOKENS, TIMEOUT_SECONDS, AIErrorCode
from src.ai.exceptions import AIError


@dataclass
class InputFile:
    """A file the model reads itself, such as a scanned PDF with no text in it."""

    filename: str
    content_type: str
    data: bytes


@dataclass
class Answer[T: BaseModel]:
    output: T | None
    input_tokens: int
    output_tokens: int


@lru_cache
def _get_client() -> openai.AsyncOpenAI:
    api_key = ai_settings.OPEN_AI_API_KEY.get_secret_value()
    if not api_key:
        raise AIError(AIErrorCode.NOT_CONFIGURED, can_retry=False)
    # No retries here: the background job already repeats, with a limit
    return openai.AsyncOpenAI(api_key=api_key, timeout=TIMEOUT_SECONDS, max_retries=0)


def _build_input(
    content: str, file: InputFile | None, pictures: Sequence[InputFile]
) -> str | list[dict]:
    if file is None and not pictures:
        return content
    parts: list[dict[str, str]] = []
    if file is not None:
        parts.append(
            {
                "type": "input_file",
                "filename": file.filename,
                "file_data": _encode(file),
            }
        )
    parts += [
        {"type": "input_image", "image_url": _encode(picture), "detail": "high"}
        for picture in pictures
    ]
    return [
        {"role": "user", "content": [*parts, {"type": "input_text", "text": content}]}
    ]


def _encode(file: InputFile) -> str:
    encoded = base64.b64encode(file.data).decode("ascii")
    return f"data:{file.content_type};base64,{encoded}"


async def generate[T: BaseModel](
    output_type: type[T],
    *,
    model: str,
    instructions: str,
    content: str,
    file: InputFile | None = None,
    pictures: Sequence[InputFile] = (),
) -> Answer[T]:
    """Ask for an answer in the shape of `output_type`. `output` is None if declined.

    `file` and `pictures` are sent inline, so OpenAI keeps no copy of them.
    """
    try:
        response = await _get_client().responses.parse(
            model=model,
            instructions=instructions,
            input=_build_input(content, file, pictures),
            text_format=output_type,
            max_output_tokens=MAX_OUTPUT_TOKENS,
            # Resumes are personal data, so OpenAI should not keep the answer
            store=False,
        )
    except ValidationError:
        # `from None`, because the error text repeats the answer
        raise AIError(AIErrorCode.ANSWER_NOT_VALID, can_retry=True) from None
    except openai.APITimeoutError as exc:
        raise AIError(AIErrorCode.TIMEOUT, can_retry=True) from exc
    except openai.RateLimitError as exc:
        if exc.code == "insufficient_quota":
            raise AIError(AIErrorCode.NO_CREDIT, can_retry=False) from exc
        raise AIError(AIErrorCode.RATE_LIMITED, can_retry=True) from exc
    except (openai.APIConnectionError, openai.InternalServerError) as exc:
        raise AIError(AIErrorCode.UNAVAILABLE, can_retry=True) from exc
    except openai.OpenAIError as exc:
        # A wrong key, model or request: the same call would fail again
        raise AIError(AIErrorCode.REQUEST_REFUSED, can_retry=False) from exc
    usage = response.usage
    return Answer(
        output=response.output_parsed,
        input_tokens=usage.input_tokens if usage else 0,
        output_tokens=usage.output_tokens if usage else 0,
    )


async def close() -> None:
    if _get_client.cache_info().currsize:
        await _get_client().close()
