from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from src.messages.constants import LABELS, NO_NAME


def hide_placeholders(text: str) -> str:
    """For people: a label where the email gets a link or a code."""
    for placeholder, label in LABELS.items():
        text = text.replace(placeholder, label)
    return text


def restore_placeholders(text: str) -> str:
    """The other way round, for a text that a person has edited."""
    for placeholder, label in LABELS.items():
        text = text.replace(label, placeholder)
    return text


def first_name(name: str) -> str:
    parts = name.split()
    return parts[0] if parts else NO_NAME


def _to_local(moment: datetime, time_zone: str) -> datetime:
    try:
        return moment.astimezone(ZoneInfo(time_zone))
    except (KeyError, ValueError):
        return moment.astimezone(UTC)


def format_day(moment: datetime, time_zone: str) -> str:
    """Such as `27 December 2026`, on the calendar of this timezone."""
    local = _to_local(moment, time_zone)
    return f"{local.day} {local:%B %Y}"


def format_moment(moment: datetime, time_zone: str) -> str:
    """Such as `27 December 2026, 10:00 AM (Asia/Kolkata)`."""
    local = _to_local(moment, time_zone)
    zone_name = "UTC" if local.tzinfo is UTC else time_zone
    return f"{format_day(moment, time_zone)}, {local:%I:%M %p} ({zone_name})"


def format_time_value(value: str, time_zone: str) -> str:
    """Format an ISO time. Other text is already meant for people and stays as it is."""
    try:
        moment = datetime.fromisoformat(value)
    except ValueError:
        return value
    return value if moment.tzinfo is None else format_moment(moment, time_zone)
