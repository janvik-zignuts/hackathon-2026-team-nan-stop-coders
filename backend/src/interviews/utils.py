from datetime import datetime

from src.interviews.constants import SHORT_ANSWER_WORDS, WindowState
from src.interviews.models import InterviewWindow


def window_state(window: InterviewWindow, now: datetime) -> WindowState:
    if now < window.starts_at:
        return WindowState.UPCOMING
    return WindowState.OPEN if now < window.ends_at else WindowState.PASSED


def is_window_open(window: InterviewWindow | None, now: datetime) -> bool:
    """Whether an interview can start now. Without a window it cannot."""
    return window is not None and window_state(window, now) == WindowState.OPEN


def is_short_answer(answer: str) -> bool:
    return len(answer.split()) < SHORT_ANSWER_WORDS


def shorten_quote(value: str, limit: int) -> str:
    """The start of a text on one line, cut after a whole word."""
    line = " ".join(value.split())
    if len(line) <= limit:
        return line
    # One character is left for the ellipsis. A space right after the cut means that
    # the last word is complete
    start = line[:limit]
    whole_words = start.rpartition(" ")[0]
    return f"{whole_words or start[:-1]}…"
