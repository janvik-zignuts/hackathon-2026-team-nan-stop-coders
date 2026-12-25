import hashlib
import re
from collections.abc import Sequence

# A mark is about the skill. A reason about honesty makes the whole mark unusable
_HONESTY_WORDS = re.compile(
    r"\b(?:cheat\w*|copied|dishonest\w*|plagiari\w*"
    r"|(?:ai|machine|chatgpt)[\s-]*(?:written|generated|authored|produced)"
    r"|(?:written|generated|authored|produced)\s+(?:by|with|using)\s+"
    r"(?:an?\s+)?(?:ai|artificial intelligence|chatgpt|machine))\b",
    re.IGNORECASE,
)

# "All of the above" only makes sense in the order the team wrote it
_NAMES_OTHER_OPTIONS = re.compile(
    r"\b(?:(?:all|none|any|both|neither|either|one|two|some)\s+of\s+(?:the\s+)?"
    r"(?:above|below|these|those|them)"
    r"|(?:the\s+)?(?:above|below|previous|preceding|following)\s+(?:options?|answers?)"
    r"|(?:options?|answers?)\s+(?:[a-f]|[1-6])"
    r"|(?:both|either|neither)\s+(?:[a-f]|[1-6])\s+(?:and|or|nor)\s+(?:[a-f]|[1-6])"
    r"|(?:[a-f]|[1-6])\s*(?:and|or|&|,)\s*(?:[a-f]|[1-6])(?:\s+only)?\s*$"
    r"|only\s+(?:[a-f]|[1-6])\s*$)",
    re.IGNORECASE,
)


def _place(*parts: str) -> str:
    """A fixed place for one item. The same person always gets the same order."""
    return hashlib.sha256(":".join(parts).encode()).hexdigest()


def shuffle_ids(attempt_id: str, question_ids: Sequence[str]) -> list[str]:
    """The questions of a test in this attempt's own order."""
    return sorted(question_ids, key=lambda item: _place(attempt_id, item))


def shuffle_options(
    attempt_id: str, question_id: str, options: Sequence[str]
) -> list[int]:
    """The original index of each option, in the order this attempt shows them."""
    order = list(range(len(options)))
    if any(_NAMES_OTHER_OPTIONS.search(option) for option in options):
        return order
    return sorted(order, key=lambda i: _place(attempt_id, question_id, str(i)))


def _join_whitespace(text: str) -> str:
    return " ".join(text.split())


def is_quote_in(quote: str, texts: list[str]) -> bool:
    """Whether the quote is in one of the texts word for word, apart from spacing."""
    wanted = _join_whitespace(quote)
    return bool(wanted) and any(wanted in _join_whitespace(text) for text in texts)


def mentions_honesty(reason: str) -> bool:
    return _HONESTY_WORDS.search(reason) is not None
