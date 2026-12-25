"""Checks a question that no person wrote, before an interviewer may ask it."""

import re
from collections.abc import Iterable

from voice_agent.guardrails import find_blocked

MAX_WORDS = 45
# Two questions that share this much of their words ask the same thing
SAME_QUESTION = 0.75
_COMMON = frozenset(
    "a an the and or but so of to in on at for with from by as is are was were be been "
    "do did does have has had you your yours i me my we our us it its this that these "
    "those what which who how why when where can could would will shall should tell me "
    "about describe explain give example please more one some any there then".split()
)


def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9+#']+", text.lower())) - _COMMON


def is_repetition(text: str, asked: Iterable[str]) -> bool:
    words = _words(text)
    if not words:
        return False
    for earlier in asked:
        other = _words(earlier)
        # A very short follow-up can lie inside a long question without repeating it
        is_comparable = bool(other) and (len(words) >= 3 or words == other)
        if (
            is_comparable
            and len(words & other) / min(len(words), len(other)) >= SAME_QUESTION
        ):
            return True
    return False


def problem_with(text: str, *, asked: Iterable[str], allowed: str = "") -> str | None:
    """Why this question may not be asked, or None. `allowed` is the planned question."""
    text = text.strip()
    if not text:
        return "empty"
    if len(text.split()) > MAX_WORDS:
        return "too_long"
    if text.count("?") > 1:
        return "several_questions"
    if (blocked := find_blocked(text, allowed=allowed)) is not None:
        return blocked.value
    return "repeated" if is_repetition(text, asked) else None


def is_known_skill(skill: str | None, known: Iterable[str]) -> bool:
    """Only skills of the job may be explored, whatever else the resume mentions."""
    if not skill:
        return True
    wanted = skill.casefold().strip()
    return any(wanted == name.casefold().strip() for name in known)
