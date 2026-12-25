import re

# A mark is about the skill. A reason about honesty makes the whole mark unusable
_HONESTY_WORDS = re.compile(
    r"\b(?:cheat\w*|copied|dishonest\w*|plagiari\w*"
    r"|(?:ai|machine|chatgpt)[\s-]*(?:written|generated|authored|produced)"
    r"|(?:written|generated|authored|produced)\s+(?:by|with|using)\s+"
    r"(?:an?\s+)?(?:ai|artificial intelligence|chatgpt|machine))\b",
    re.IGNORECASE,
)


def _join_whitespace(text: str) -> str:
    return " ".join(text.split())


def is_quote_in(quote: str, texts: list[str]) -> bool:
    """Whether the quote is in one of the texts word for word, apart from spacing."""
    wanted = _join_whitespace(quote)
    return bool(wanted) and any(wanted in _join_whitespace(text) for text in texts)


def mentions_honesty(reason: str) -> bool:
    return _HONESTY_WORDS.search(reason) is not None
