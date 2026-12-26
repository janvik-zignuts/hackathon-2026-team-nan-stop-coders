import io
import logging
import re
import zipfile
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from pathlib import PurePosixPath
from typing import Any

from docx import Document
from docx.oxml.ns import qn
from pypdf import PdfReader

from src.campaigns.models import CampaignRule
from src.candidates.constants import (
    DETAIL_MAX_LENGTH,
    EMAIL_MAX_LENGTH,
    MATCH_POINTS,
    MAX_DOCX_PARTS,
    MAX_DOCX_SIZE,
    MAX_DOCX_XML_SIZE,
    MAX_EXPERIENCE,
    MAX_MARKS,
    MAX_QUOTE_LENGTH,
    MAX_RESUME_CHARACTERS,
    MAX_RESUME_PAGES,
    MAX_YEAR,
    MIN_RESUME_CHARACTERS,
    MIN_YEAR,
    NAME_MAX_LENGTH,
    PHONE_MAX_LENGTH,
    CandidateSource,
    MatchResult,
    RowProblem,
    RuleName,
    RuleResult,
)
from src.candidates.schemas import (
    ApplicantDetails,
    SkillMatch,
    UploadRow,
    clean_line,
    is_phone,
)
from src.files.constants import FileExtension

logger = logging.getLogger(__name__)

# Who can apply


def normalise_degree(value: str) -> str:
    """`B.Tech`, `b tech` and `BTECH` are the same degree."""
    return re.sub(r"[.\s]", "", value).casefold()


def _normalise_place(value: str) -> str:
    return " ".join(value.split()).casefold()


def _format_number(value: Decimal) -> str:
    text = f"{value:f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def _describe_years(year_from: int | None, year_to: int | None) -> str:
    if year_from is None:
        return f"{year_to} or earlier"
    if year_to is None:
        return f"{year_from} or later"
    return str(year_from) if year_from == year_to else f"{year_from} to {year_to}"


def check_rules(
    rule: CampaignRule | None,
    *,
    degree: str,
    graduation_year: int | None,
    marks_percent: Decimal | None,
    experience_years: Decimal | None,
    location: str,
) -> tuple[RuleResult, list[dict[str, Any]]]:
    """Compare the given details with the rules. A missing value is never "not met".

    The reasons hold only the rules that are not met or cannot be checked.
    """
    reasons: list[dict[str, Any]] = []
    if rule is None:
        return RuleResult.MET, reasons

    def check(name: RuleName, expected: str, actual: str, is_met: bool) -> None:
        if actual and is_met:
            return
        reasons.append(
            {
                "rule": name.value,
                "result": (RuleResult.NOT_MET if actual else RuleResult.UNKNOWN).value,
                "expected": expected,
                "actual": actual,
            }
        )

    degrees = {normalise_degree(item) for item in rule.degrees} - {""}
    if degrees:
        given = normalise_degree(degree)
        expected = " or ".join(rule.degrees)
        check(RuleName.DEGREE, expected, degree if given else "", given in degrees)
    if rule.year_from is not None or rule.year_to is not None:
        year = graduation_year or 0
        check(
            RuleName.GRADUATION_YEAR,
            _describe_years(rule.year_from, rule.year_to),
            str(graduation_year) if graduation_year is not None else "",
            (rule.year_from is None or year >= rule.year_from)
            and (rule.year_to is None or year <= rule.year_to),
        )
    if rule.min_marks is not None:
        check(
            RuleName.MARKS,
            f"At least {_format_number(rule.min_marks)}%",
            "" if marks_percent is None else f"{_format_number(marks_percent)}%",
            marks_percent is not None and marks_percent >= rule.min_marks,
        )
    if rule.min_experience is not None:
        check(
            RuleName.EXPERIENCE,
            f"At least {_format_number(rule.min_experience)} years",
            ""
            if experience_years is None
            else f"{_format_number(experience_years)} years",
            experience_years is not None and experience_years >= rule.min_experience,
        )
    places = {_normalise_place(item) for item in rule.locations} - {""}
    if places:
        check(
            RuleName.LOCATION,
            " or ".join(rule.locations),
            location.strip(),
            _normalise_place(location) in places,
        )

    results = {reason["result"] for reason in reasons}
    if RuleResult.NOT_MET in results:
        return RuleResult.NOT_MET, reasons
    return (RuleResult.UNKNOWN if reasons else RuleResult.MET), reasons


# Upload a list

_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
_NUMBER = re.compile(r"-?[0-9]{1,9}(\.[0-9]{1,9})?")


@dataclass
class CheckedRow:
    row: int
    name: str
    email: str
    problems: list[str]
    # Empty when the row has a problem
    details: ApplicantDetails | None = None
    source: CandidateSource = CandidateSource.CSV_IMPORT


def normalise_email(email: str) -> str:
    return email.strip().lower()


def _read_number(value: str) -> Decimal | None:
    return Decimal(value) if _NUMBER.fullmatch(value) else None


def _read_source(value: str) -> CandidateSource | None:
    """`Job portal` and `JOB_PORTAL` are the same source. Empty means a CSV import."""
    if not value:
        return CandidateSource.CSV_IMPORT
    name = re.sub(r"[\s_-]+", "_", value.strip().upper())
    return CandidateSource(name) if name in set(CandidateSource) else None


def _check_row(number: int, raw: UploadRow) -> CheckedRow:
    problems: list[str] = []
    email = normalise_email(raw.email)
    if not raw.name:
        problems.append(RowProblem.NAME_MISSING)
    if not email:
        problems.append(RowProblem.EMAIL_MISSING)
    elif not _EMAIL.fullmatch(email):
        problems.append(RowProblem.EMAIL_NOT_COMPLETE)
    for value, limit, problem in (
        (raw.name, NAME_MAX_LENGTH, RowProblem.NAME_TOO_LONG),
        (email, EMAIL_MAX_LENGTH, RowProblem.EMAIL_TOO_LONG),
        (raw.phone, PHONE_MAX_LENGTH, RowProblem.PHONE_TOO_LONG),
        (raw.degree, DETAIL_MAX_LENGTH, RowProblem.DEGREE_TOO_LONG),
        (raw.location, DETAIL_MAX_LENGTH, RowProblem.LOCATION_TOO_LONG),
    ):
        if len(value) > limit:
            problems.append(problem)
    if raw.phone and len(raw.phone) <= PHONE_MAX_LENGTH and not is_phone(raw.phone):
        problems.append(RowProblem.PHONE_NOT_CORRECT)

    year = _read_number(raw.year)
    if raw.year and (year is None or year != year.to_integral_value()):
        problems.append(RowProblem.YEAR_NOT_NUMBER)
    elif year is not None and not MIN_YEAR <= year <= MAX_YEAR:
        problems.append(RowProblem.YEAR_NOT_CORRECT)
    marks_text = raw.marks.removesuffix("%").strip()
    marks = _read_number(marks_text)
    if raw.marks and marks is None:
        problems.append(RowProblem.MARKS_NOT_NUMBER)
    elif marks is not None and not 0 <= marks <= MAX_MARKS:
        problems.append(RowProblem.MARKS_OUT_OF_RANGE)
    experience = _read_number(raw.experience)
    if raw.experience and experience is None:
        problems.append(RowProblem.EXPERIENCE_NOT_NUMBER)
    elif experience is not None and not 0 <= experience <= MAX_EXPERIENCE:
        problems.append(RowProblem.EXPERIENCE_OUT_OF_RANGE)

    source = _read_source(raw.source)
    if source is None:
        problems.append(RowProblem.SOURCE_NOT_KNOWN)

    checked = CheckedRow(
        row=number,
        name=raw.name,
        email=email,
        problems=problems,
        source=source or CandidateSource.OTHER,
    )
    if not problems:
        checked.details = ApplicantDetails(
            name=raw.name,
            phone=raw.phone,
            degree=raw.degree,
            graduation_year=None if year is None else int(year),
            marks_percent=marks,
            experience_years=experience,
            location=raw.location,
        )
    return checked


def check_rows(
    rows: Sequence[UploadRow], existing_emails: Collection[str]
) -> list[CheckedRow]:
    """Check every row. Of several good rows with one email, only the first is ready."""
    first_rows: dict[str, int] = {}
    checked_rows = []
    for number, raw in enumerate(rows, start=1):
        checked = _check_row(number, raw)
        if checked.email in existing_emails:
            checked.problems.append(RowProblem.ALREADY_ADDED)
        elif checked.email in first_rows:
            checked.problems.append(RowProblem.repeated(first_rows[checked.email]))
        elif not checked.problems:
            first_rows[checked.email] = number
        if checked.problems:
            checked.details = None
        checked_rows.append(checked)
    return checked_rows


def email_from_filename(filename: str) -> str | None:
    """`Meera@mail.example.pdf` belongs to `meera@mail.example`."""
    name = filename.replace("\\", "/").rsplit("/", 1)[-1].strip().lower()
    suffix = PurePosixPath(name).suffix
    if suffix not in (FileExtension.PDF, FileExtension.DOCX):
        return None
    return name.removesuffix(suffix).strip()


# Text of a resume


def extract_text(content: bytes, extension: str) -> str:
    """Read the text of a PDF or DOCX. Empty when it has none or cannot be read.

    Slow and blocking, so run it in a thread.
    """
    try:
        if extension == FileExtension.PDF:
            lines = _read_pdf(content)
        else:
            lines = _read_docx(content)
        text = _join_lines(lines)
    except Exception as exc:
        # A broken file can fail in many ways. The message could hold its text
        logger.warning("A resume could not be read: %s", type(exc).__name__)
        return ""
    return text if len(text) >= MIN_RESUME_CHARACTERS else ""


def _read_pdf(content: bytes) -> Iterable[str]:
    reader = PdfReader(io.BytesIO(content))
    # Some files are locked for editing only, and open with an empty password
    if reader.is_encrypted and not reader.decrypt(""):
        return
    for number, page in enumerate(reader.pages):
        if number >= MAX_RESUME_PAGES:
            return
        yield from page.extract_text().splitlines()


def _read_docx(content: bytes) -> Iterable[str]:
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        parts = archive.infolist()
    xml_sizes = [p.file_size for p in parts if p.filename.endswith((".xml", ".rels"))]
    if (
        len(parts) > MAX_DOCX_PARTS
        or sum(part.file_size for part in parts) > MAX_DOCX_SIZE
        or sum(xml_sizes) > MAX_DOCX_XML_SIZE
    ):
        logger.warning("A resume was not read, because it unpacks to a very large file")
        return
    # Every paragraph in reading order, also inside tables and text boxes
    for paragraph in Document(io.BytesIO(content)).element.body.iter(qn("w:p")):
        yield from paragraph.text.splitlines()


def _join_lines(lines: Iterable[str]) -> str:
    """Drop empty lines, and stop at the limit without reading the rest."""
    kept: list[str] = []
    size = 0
    for line in lines:
        cleaned = clean_line(line)
        if not cleaned:
            continue
        kept.append(cleaned)
        size += len(cleaned) + 1
        if size >= MAX_RESUME_CHARACTERS:
            break
    return "\n".join(kept)[:MAX_RESUME_CHARACTERS]


# Personal details are removed before the AI reads a resume

_EMAIL_IN_TEXT = re.compile(r"[\w.+-]+\s?@\s?[\w-]+(?:\.[\w-]+)+")
_LINK = re.compile(
    r"(?:https?://|www\.)\S+"
    r"|\b(?:[\w-]+\.)*(?:linkedin|github|gitlab|behance|dribbble|medium|leetcode"
    r"|hackerrank|kaggle|facebook|instagram|twitter)\.(?:com|io|net)\S*"
    # Not .net or .io, because of "ASP.NET/C#" and "Socket.io/Redis"
    r"|\b(?:[\w-]+\.)+(?:com|in|org|dev)/\S+",
    re.IGNORECASE,
)
_PHONE = re.compile(r"\(?\+?\d[\d ().-]{7,}\d")
_YEAR = re.compile(r"(?:19|20)\d\d")
_ADDRESS_LABEL = re.compile(
    r"^\W*(?:(?:permanent|current|present|home|postal|mailing|residential)\s+)?"
    r"address\b\W*(?P<rest>.*)$",
    re.IGNORECASE,
)
_ADDRESS_WORD = re.compile(
    r"\b(?:street|road|rd|nagar|colony|avenue|lane|flat|apartment|apartments|apt"
    r"|house no|plot no|society|taluka|landmark|pin ?code|zip ?code)\b",
    re.IGNORECASE,
)
# An Indian postcode at the end of a line, such as "Ahmedabad, Gujarat - 380015, India"
_POSTCODE = re.compile(r"[,:\u2013-]\s*[1-9]\d{2} ?\d{3}\s*(?:,\s*\w+\s*)?\.?$")


def _remove_phone(match: re.Match[str]) -> str:
    groups = re.findall(r"\d+", match.group())
    is_long_enough = 10 <= sum(len(group) for group in groups) <= 15
    # "2019 - 2023" and "06.2019 - 08.2021" are dates
    has_year = any(_YEAR.fullmatch(group) for group in groups)
    is_date = has_year and all(
        len(group) <= 2 or _YEAR.fullmatch(group) for group in groups
    )
    return " " if is_long_enough and not is_date else match.group()


def _name_pattern(
    names: Iterable[str], skill_names: Iterable[str]
) -> re.Pattern[str] | None:
    skill_words = {
        word for name in skill_names for word in re.findall(r"\w+", name.casefold())
    }
    patterns: set[str] = set()
    for name in names:
        words = name.split()
        if not words:
            continue
        patterns.add(r"\s+".join(re.escape(word) for word in words))
        # A name can also be a skill, such as Ruby. Then only the full name is removed
        patterns.update(
            re.escape(word)
            for word in words
            if len(word) >= 3 and word.casefold() not in skill_words
        )
    if not patterns:
        return None
    # The longest first, so the full name goes before its parts
    options = "|".join(sorted(patterns, key=len, reverse=True))
    return re.compile(rf"(?<!\w)(?:{options})(?!\w)", re.IGNORECASE)


def remove_personal_details(
    text: str,
    *,
    names: Iterable[str],
    email: str,
    phone: str,
    skill_names: Iterable[str],
) -> str:
    """Remove name, email, phone, links and address. The rest stays word for word."""
    name_pattern = _name_pattern(names, skill_names)
    exact_values = [value for value in (email.strip(), phone.strip()) if value]
    kept = []
    drop_next = False
    for line in text.splitlines():
        if drop_next:
            drop_next = False
            continue
        label = _ADDRESS_LABEL.match(line)
        if label:
            # The address itself is often on the line after its label
            drop_next = not label["rest"].strip()
            continue
        if _POSTCODE.search(line) or (
            _ADDRESS_WORD.search(line) and "," in line and re.search(r"\d", line)
        ):
            continue
        for value in exact_values:
            line = re.sub(re.escape(value), " ", line, flags=re.IGNORECASE)
        line = _EMAIL_IN_TEXT.sub(" ", line)
        line = _LINK.sub(" ", line)
        line = _PHONE.sub(_remove_phone, line)
        if name_pattern:
            line = name_pattern.sub(" ", line)
        line = clean_line(line)
        if re.search(r"\w", line):
            kept.append(line)
    return "\n".join(kept)


# Resume match


@dataclass
class SkillToMatch:
    id: str
    name: str
    weight: int


def _as_word(text: str) -> str:
    # "C" is not found in "C++" or "C#", and "Java" is not found in "JavaScript"
    return rf"(?<!\w){re.escape(text)}(?![\w+#])"


def _shorten_quote(quote: str) -> str:
    if len(quote) <= MAX_QUOTE_LENGTH:
        return quote
    return quote[:MAX_QUOTE_LENGTH].rsplit(" ", 1)[0]


def check_quotes(
    skills: Sequence[SkillToMatch], answers: Iterable[SkillMatch], cleaned_text: str
) -> list[dict[str, Any]]:
    """Turn the AI's answer into one item per skill.

    A quote that is not in the resume word for word makes the skill `missing`, and so
    does a skill without an answer. Numbers outside the list are ignored.
    """
    resume = " ".join(cleaned_text.split())
    by_number: dict[int, SkillMatch] = {}
    for answer in answers:
        by_number.setdefault(answer.skill_number, answer)

    items = []
    for number, skill in enumerate(skills, start=1):
        answer = by_number.get(number)
        result, quote = MatchResult.MISSING, ""
        if answer is not None and answer.result != MatchResult.MISSING:
            found = " ".join(answer.quote.split())
            if found and re.search(rf"(?<!\w){re.escape(found)}(?!\w)", resume):
                result, quote = answer.result, _shorten_quote(found)
        items.append({"skill_id": skill.id, "result": result.value, "quote": quote})
    return items


# Too common to say anything about a skill
_COMMON_WORDS = {"and", "skill", "skills", "knowledge", "basic", "with", "the", "for"}


def match_words(
    skills: Sequence[SkillToMatch], cleaned_text: str
) -> list[dict[str, Any]]:
    """Match without AI: the full skill name in a line, or else one of its words."""
    lines = cleaned_text.splitlines()

    def find_line(pattern: str) -> str:
        search = re.compile(pattern, re.IGNORECASE).search
        return next((line for line in lines if search(line)), "")

    items = []
    for skill in skills:
        result, quote = MatchResult.MATCHED, find_line(_as_word(skill.name.strip()))
        if not quote:
            words = [
                word
                for word in re.findall(r"\w+", skill.name)
                if len(word) >= 3 and word.casefold() not in _COMMON_WORDS
            ]
            result = MatchResult.UNCLEAR
            quote = (
                find_line("|".join(_as_word(word) for word in words)) if words else ""
            )
        if not quote:
            result = MatchResult.MISSING
        items.append(
            {
                "skill_id": skill.id,
                "result": result.value,
                "quote": _shorten_quote(quote),
            }
        )
    return items


def calculate_match_score(
    skills: Sequence[SkillToMatch], items: Iterable[Mapping[str, Any]]
) -> int | None:
    """Share of the skills found, 0 to 100. An unclear skill counts half."""
    total = sum(skill.weight for skill in skills)
    if not total:
        return None
    weights = {skill.id: skill.weight for skill in skills}
    points = sum(
        (
            weights[item["skill_id"]] * MATCH_POINTS[MatchResult(item["result"])]
            for item in items
        ),
        Decimal(0),
    )
    return int((points / total * 100).quantize(Decimal(1), ROUND_HALF_UP))
