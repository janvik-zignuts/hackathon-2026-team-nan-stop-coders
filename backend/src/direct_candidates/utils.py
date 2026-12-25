import re
from decimal import Decimal, InvalidOperation

from src.candidates.utils import normalise_email
from src.direct_candidates.constants import (
    EMAIL_PATTERN,
    EXPERIENCE_BAND_LABELS,
    MAX_READ_SKILLS,
    MAX_SKILLS,
    NOTICE_PERIOD_LABELS,
    SKILL_MAX_LENGTH,
    ExperienceBand,
    NoticePeriod,
)

_FIND_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# Seven or more digits, with the usual separators
_FIND_PHONE = re.compile(r"\+?\d[\d ()-]{6,}\d")
_FIND_LINK = re.compile(r"(?:https?://)?(?:www\.)?[\w-]+(?:\.[\w-]+)+(?:/[^\s,;|)]*)?")
_LINKEDIN = re.compile(r"linkedin\.com/(?:in|pub)/[^\s,;|)]+", re.IGNORECASE)
_PORTFOLIO_HOSTS = ("github.com", "gitlab.com", "behance.net", "dribbble.com")
_YEARS = re.compile(r"\s*(\d{1,2}(?:\.\d+)?)\s*(?:\+|years?|yrs?)?\s*")


def band_from_years(years: Decimal | float | None) -> ExperienceBand | None:
    if years is None:
        return None
    if years < 1:
        return ExperienceBand.UNDER_1
    if years < 2:
        return ExperienceBand.FROM_1_TO_2
    if years < 5:
        return ExperienceBand.FROM_2_TO_4
    return ExperienceBand.FROM_5


def _as_link(value: str) -> str:
    value = value.rstrip(".")
    return value if value.lower().startswith("http") else f"https://{value}"


def read_contacts(text: str) -> dict[str, str]:
    """Email, phone and links, read from the text without AI."""
    email = next(
        (
            normalise_email(found)
            for found in _FIND_EMAIL.findall(text)
            if EMAIL_PATTERN.fullmatch(found)
        ),
        "",
    )
    phone = next(
        (
            " ".join(found.split())
            for found in _FIND_PHONE.findall(text)
            if 7 <= sum(char.isdigit() for char in found) <= 15
        ),
        "",
    )
    linkedin = _LINKEDIN.search(text)
    portfolio = next(
        (
            found
            for found in _FIND_LINK.findall(text)
            if any(host in found.lower() for host in _PORTFOLIO_HOSTS)
        ),
        "",
    )
    return {
        "email": email,
        "phone": phone,
        "linkedin_url": _as_link(linkedin.group(0)) if linkedin else "",
        "portfolio_url": _as_link(portfolio) if portfolio else "",
    }


def clean_skills(names: list[str], limit: int = MAX_READ_SKILLS) -> list[str]:
    """Short, distinct names, in their order."""
    seen: set[str] = set()
    kept = []
    for name in names:
        name = " ".join(name.split())[:SKILL_MAX_LENGTH]
        if name and name.casefold() not in seen:
            seen.add(name.casefold())
            kept.append(name)
        if len(kept) >= limit:
            break
    return kept


def guess_name(text: str) -> str:
    """Demo mode: the first short line made of words only."""
    for line in text.splitlines()[:5]:
        words = line.split()
        if 1 < len(words) <= 4 and all(word.isalpha() for word in words):
            return line.strip()
    return ""


# Reading the values of a list


def _key(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.casefold()).strip()


_BANDS = {_key(label): band for band, label in EXPERIENCE_BAND_LABELS.items()} | {
    _key(band): band for band in ExperienceBand
}
_NOTICE = {_key(label): notice for notice, label in NOTICE_PERIOD_LABELS.items()} | {
    _key(notice): notice for notice in NoticePeriod
}


def read_experience(value: str) -> tuple[ExperienceBand | None, Decimal | None, bool]:
    """`(band, years, ok)`. Years such as `3` or `3.5 years`, or a band's label."""
    if not value:
        return None, None, True
    band = _BANDS.get(_key(value))
    if band is not None:
        return band, None, True
    found = _YEARS.fullmatch(value.casefold())
    if found is None:
        return None, None, False
    try:
        years = Decimal(found.group(1)).quantize(Decimal("0.1"))
    except InvalidOperation:
        return None, None, False
    if years > 60:
        return None, None, False
    return band_from_years(years), years, True


def read_notice(value: str) -> tuple[NoticePeriod | None, bool]:
    """`Right away`, `30`, `30 days` or `30_days`."""
    if not value:
        return None, True
    key = _key(value)
    if key in _NOTICE:
        return _NOTICE[key], True
    if key.isdigit() or key.removesuffix(" days").isdigit():
        notice = _NOTICE.get(f"{key.removesuffix(' days')} days")
        return notice, notice is not None
    return None, False


def read_skill_list(value: str) -> list[str]:
    return clean_skills(re.split(r"[,;|]", value), MAX_SKILLS)


def job_key(title: str) -> str:
    """Job titles match without case or extra spaces."""
    return " ".join(title.split()).casefold()
