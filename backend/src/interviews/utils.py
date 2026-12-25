import re
from datetime import datetime

from src.interviews.constants import SHORT_ANSWER_WORDS, WindowState
from src.interviews.models import InterviewWindow

# Subjects that no interviewer may bring up. Whole phrases, so that "health insurance" or
# "family clinic" can still be the work of a person
_PERSONAL_TOPICS = re.compile(
    r"\b(?:"
    r"how old|your age|age group|date of birth|birth ?day|born (?:in|on)|year of birth"
    r"|marri(?:ed|age)|marital|divorc\w*|spouse|your (?:husband|wife|partner)|fianc\w+"
    r"|pregnan\w*|maternity|paternity|(?:start|plan)\w* a family|family plan\w*"
    r"|(?:your|have|having|any) (?:own )?(?:kids|children|child)"
    r"|your (?:family|parents|father|mother|siblings|brother|sister)"
    r"|your (?:faith|religio\w*|caste|community|race|ethnic\w*|nationality|origin)"
    r"|religio(?:n|us)|caste|ethnicity|nationality|native place|mother tongue"
    r"|your (?:gender|sex|sexual\w*)|sexual orientation"
    r"|your (?:own |physical |mental )*(?:health|illness|disabilit\w*|disease|condition)"
    r"|disabilit(?:y|ies)|disabled|medical history|health (?:issue|problem|condition)s?"
    r"|politic(?:al|s)|vote for|(?:your|current|last) salary|where do you live"
    r")\b",
    re.IGNORECASE,
)
# Lines of a resume that hold nothing about work
_PERSONAL_LINE = re.compile(
    r"^\W*(?:date of birth|d\.?o\.?b\.?|birth ?date|age|gender|sex|marital status"
    r"|religion|caste|nationality|blood group|father(?:['’]s)? name"
    r"|mother(?:['’]s)? name|spouse(?:['’]s)? name|husband(?:['’]s)? name"
    r"|family details?|mother tongue)\b",
    re.IGNORECASE,
)


def is_personal(*texts: str) -> bool:
    """Whether a text brings up something that has nothing to do with the job."""
    return any(_PERSONAL_TOPICS.search(text) for text in texts)


def remove_personal_lines(text: str) -> str:
    return "\n".join(
        line for line in text.splitlines() if not _PERSONAL_LINE.match(line)
    )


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
