import re
from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import segno

from src.auth.utils import build_link
from src.campaigns.constants import (
    BLOCKED_SKILL_WORDS,
    PUBLIC_PATH,
    Availability,
    CampaignStatus,
    Monitoring,
    StepKind,
)
from src.campaigns.models import Campaign, CampaignRule
from src.campaigns.schemas import Notice, NoticeSection

# Raise it when the text of the data notice changes
DATA_NOTICE_VERSION = 3

STEP_WORDS = {
    StepKind.TEST: "online test",
    StepKind.INTERVIEW: "AI interview",
    StepKind.WORK_TASK: "work task",
    StepKind.GROUP_DISCUSSION: "group discussion",
}

_BLOCKED_PATTERNS = {
    word: re.compile(rf"\b(?:{pattern})\b", re.IGNORECASE)
    for word, pattern in BLOCKED_SKILL_WORDS.items()
}


def find_blocked_word(name: str) -> str | None:
    """The word that stops this name from being a skill, or None."""
    for word, pattern in _BLOCKED_PATTERNS.items():
        if pattern.search(name):
            return word
    return None


def today_in(timezone: str) -> date:
    return datetime.now(ZoneInfo(timezone)).date()


def accepts_applications(campaign: Campaign, today: date) -> str:
    """Whether people can apply: `open`, `not_open`, `paused` or `closed`.

    `today` is the date in the organisation's timezone.
    """
    if campaign.status == CampaignStatus.CLOSED or (
        campaign.closes_on is not None and campaign.closes_on < today
    ):
        return Availability.CLOSED
    if campaign.status == CampaignStatus.PAUSED:
        return Availability.PAUSED
    if campaign.status == CampaignStatus.DRAFT or (
        campaign.opens_on is not None and campaign.opens_on > today
    ):
        return Availability.NOT_OPEN
    return Availability.OPEN


def build_public_url(slug: str) -> str:
    return build_link(PUBLIC_PATH, slug)


def create_qr_svg(url: str) -> str:
    # A white background, so it can also be scanned on a dark page
    return segno.make(url, error="m").svg_inline(scale=8, omitsize=True, light="white")


def _number(value: Decimal) -> str:
    text = f"{value:f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def describe_rules(rule: CampaignRule | None) -> list[str]:
    """Who can apply, one sentence for each rule. Empty when nothing matters."""
    if rule is None:
        return []
    lines: list[str] = []
    if rule.degrees:
        lines.append(f"Degree: {' or '.join(rule.degrees)}")
    if rule.year_from is not None and rule.year_to is not None:
        lines.append(
            f"Graduates in {rule.year_from}"
            if rule.year_from == rule.year_to
            else f"Graduates from {rule.year_from} until {rule.year_to}"
        )
    elif rule.year_from is not None:
        lines.append(f"Graduates in {rule.year_from} or later")
    elif rule.year_to is not None:
        lines.append(f"Graduates in {rule.year_to} or earlier")
    if rule.min_marks is not None:
        lines.append(f"Marks of {_number(rule.min_marks)}% or more")
    if rule.min_experience is not None:
        years = _number(rule.min_experience)
        unit = "year" if years == "1" else "years"
        lines.append(f"{years} {unit} of experience or more")
    if rule.locations:
        lines.append(f"Location: {' or '.join(rule.locations)}")
    return lines


# Notices for candidates


def _describe_retention(retention_days: int | None) -> str:
    if retention_days is None:
        return "a period the company still has to set"
    if retention_days % 365 == 0:
        months = retention_days // 365 * 12
    elif retention_days % 30 == 0:
        months = retention_days // 30
    else:
        return f"{retention_days} days"
    return "1 month" if months == 1 else f"{months} months"


def build_data_notice(
    *, organisation_name: str, retention_days: int | None, has_interview: bool
) -> Notice:
    """What a candidate reads before applying."""
    ai_items = [
        (
            "AI compares your resume with the skills for this job and suggests marks for "
            "your answers."
        ),
        "AI never decides. A person at the company makes every decision.",
    ]
    if has_interview:
        ai_items.insert(0, "You will talk to an AI interviewer, not a person.")
        ai_items.append("It can ask about the work in your resume.")
        ai_items.append("You can ask for an interview with a person instead.")
    return Notice(
        title="How your data is used",
        version=DATA_NOTICE_VERSION,
        sections=[
            NoticeSection(
                heading="Who uses it",
                items=[
                    f"{organisation_name} uses Verviq to hire for this job.",
                    (
                        "Only people who work on hiring at this company can read your "
                        "application."
                    ),
                ],
            ),
            NoticeSection(
                heading="What is saved",
                items=[
                    "The details you fill in, and your resume.",
                    "Your answers, as text.",
                    (
                        "What the browser notices during a step. You read the full list "
                        "before each step starts."
                    ),
                    (
                        "Sound, video or pictures of an AI interview, only when you agree "
                        "to it right before that interview."
                    ),
                    "No other sound, video or pictures.",
                ],
            ),
            NoticeSection(heading="How AI is used", items=ai_items),
            NoticeSection(
                heading="What is never scored",
                items=[
                    (
                        "Accent, appearance, emotion, confidence, disability, age, gender, "
                        "religion and caste."
                    ),
                ],
            ),
            NoticeSection(
                heading="How long it is kept",
                items=[f"Your data is kept for {_describe_retention(retention_days)}."],
            ),
            NoticeSection(
                heading="What you can ask for",
                items=[
                    "Extra time, fewer checks or other help.",
                    "Deletion of your data, at any time from your page.",
                ],
            ),
        ],
    )


def build_monitoring_notice(
    *,
    kind: StepKind,
    monitoring: Monitoring,
    version: int,
    has_camera_checks: bool = False,
    is_in_person: bool = False,
) -> Notice:
    """What is checked during one step. Read before anything is checked.

    For a person with approved `camera_off`, pass `Monitoring.SCREEN`. With camera checks,
    pictures can leave their computer, so nothing here may say that they never do.
    """
    step = STEP_WORDS[kind]
    checked = [
        "Leaving the screen, and for how long.",
        "Using another window for 2 seconds or more.",
        "Closing full screen.",
        "Copying and pasting: only the number of characters, never the text.",
    ]
    no_media = "No pictures, video or sound."
    if kind == StepKind.INTERVIEW:
        no_media = (
            "No pictures, video or sound, unless you agree to a recording right before "
            "the interview."
        )
        if has_camera_checks:
            no_media = (
                "No pictures, video or sound, unless you agree to a recording or to "
                "camera checks right before the interview."
            )
    not_saved = [no_media, "No copied or pasted text."]
    if monitoring == Monitoring.SCREEN_CAMERA:
        checked.append(
            "With the camera: no face, or more than one face, for several seconds. "
            "This is checked on your own computer."
        )
        if not has_camera_checks:
            not_saved.insert(0, "The camera picture never leaves your computer.")
    if kind == StepKind.INTERVIEW:
        not_saved.append("Without a recording, only the text of what you say is saved.")
    if is_in_person:
        # Held on the computers of the company, so nothing of the candidate is checked
        checked = [
            (
                "Pauses, a muted microphone and lost connections of the computers in "
                "the room."
            ),
        ]
        not_saved = [
            (
                "No sound, unless you agree to a recording right before the interview. "
                "Never pictures or video."
            ),
            not_saved[-1],
        ]
    return Notice(
        title=f"What is checked during your {step}",
        version=version,
        sections=[
            NoticeSection(heading="What is checked", items=checked),
            NoticeSection(heading="What is not saved", items=not_saved),
            NoticeSection(
                heading="What happens when something is noticed",
                items=[
                    "A note is made and you carry on. The step does not stop.",
                    (
                        "You can explain each note at the end. Saying nothing is not held "
                        "against you."
                    ),
                    (
                        "A note never changes a mark and never rejects you. A person "
                        "reads it."
                    ),
                ],
            ),
            NoticeSection(
                heading="If you do not agree or need help",
                items=[
                    (
                        "Tell the company before you start. You can ask for fewer checks "
                        "or an interview with a person."
                    ),
                ],
            ),
        ],
    )
