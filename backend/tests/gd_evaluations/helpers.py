"""A discussion written as a script. The clock runs with the words."""

from datetime import UTC, datetime, timedelta

from src.gd_evaluations.utils import Discussion, Event, Line

NAMES = {"candidate": "Rahul", "m": "Ishaan", "a": "Nandini", "b": "Arjun", "c": "Riya"}
START = datetime(2026, 12, 26, 10, tzinfo=UTC)


class Script:
    def __init__(self) -> None:
        self.now = START
        self.lines: list[Line] = []
        self.events: list[Event] = []

    def say(self, who: str, text: str, seconds: float | None = None, **options) -> Line:
        begin = self.now
        length = len(text.split()) / 2.6 if seconds is None else seconds
        self.now += timedelta(seconds=length + 0.4)
        line = Line(
            id=options.pop("id", f"l{len(self.lines)}"),
            speaker_id=who,
            name=NAMES[who],
            text=text,
            started_at=begin,
            ended_at=begin + timedelta(seconds=length),
            phase=options.pop("phase", "gd_discussion"),
            is_moderator=who == "m",
            **options,
        )
        self.lines.append(line)
        return line

    def note(self, category: str, detail: str = "") -> None:
        self.events.append(Event(category, detail, self.now))

    def wait(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)

    def build(self, **options) -> Discussion:
        return Discussion(
            lines=self.lines,
            events=self.events,
            names=NAMES,
            share_min=options.pop("share_min", 25),
            share_max=options.pop("share_max", 35),
            **options,
        )
