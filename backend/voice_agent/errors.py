"""Describes a technical error without anything a candidate said."""

import traceback
from pathlib import Path

from voice_agent.contract import ErrorRecord
from voice_agent.ids import new_id, utc_now

MAX_FRAMES = 25


def safe_stack(exc: BaseException) -> str:
    """File, line and function only. The text of an exception can hold candidate data."""
    parts = []
    current: BaseException | None = exc
    while current is not None and len(parts) < MAX_FRAMES * 2:
        parts.append(type(current).__name__)
        for frame in traceback.extract_tb(current.__traceback__)[-MAX_FRAMES:]:
            name = "/".join(Path(frame.filename).parts[-3:])
            parts.append(f"  {name}:{frame.lineno} in {frame.name}")
        current = current.__cause__ or current.__context__
    return "\n".join(parts)[:8000]


def describe_error(
    exc: BaseException,
    *,
    component: str,
    operation: str,
    is_recovered: bool,
    agent_id: str | None = None,
    question_id: str | None = None,
    retries: int = 0,
) -> ErrorRecord:
    return ErrorRecord(
        record_id=new_id(),
        at=utc_now(),
        component=component,
        operation=operation,
        error_type=type(exc).__name__,
        stack=safe_stack(exc),
        agent_id=agent_id,
        question_id=question_id,
        retries=retries,
        is_recovered=is_recovered,
    )
