"""Turns what the pictures show into events. Pure: the time is passed in.

Each rule has a condition. Once it was true without a break for long enough, the rule
fires once for this episode. The episode ends as soon as the condition is false.
"""

import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from functools import partial
from typing import Any

from proctor_worker.contract import (
    EventMode,
    EventType,
    ProctoringSettings,
    Severity,
)
from proctor_worker.geometry import Direction
from proctor_worker.thresholds import PRESETS, Thresholds

PHONE = "cell phone"
LAPTOP = "laptop"


@dataclass(frozen=True)
class Device:
    label: str
    score: float
    # Left, top, right, bottom in pixels
    box: tuple[int, int, int, int]


@dataclass(frozen=True)
class Signals:
    """What one picture shows. Head and gaze are only known for exactly one face."""

    people: int
    faces: int
    brightness: float
    devices: tuple[Device, ...] = ()
    head: Direction = Direction.CENTER
    gaze: Direction = Direction.CENTER
    gaze_confidence: float = 0


@dataclass(frozen=True)
class Firing:
    type: EventType
    severity: Severity
    mode: EventMode
    # Seconds since 1970
    at: float
    episode_id: str | None = None
    duration_ms: int | None = None
    details: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class _Rule:
    name: str
    is_on: bool
    applies: Callable[[Signals], bool]
    # Seconds, type and severity. A later step belongs to the same episode
    steps: tuple[tuple[float, EventType, Severity], ...]
    describe: Callable[[Signals], dict[str, Any]]


@dataclass
class _Episode:
    since: float
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    fired: int = 0


def _count_people(signals: Signals) -> int:
    # Each finds people that the other misses
    return max(signals.people, signals.faces)


def _describe_devices(signals: Signals) -> dict[str, Any]:
    return {
        "devices": [
            {"label": device.label, "score": round(device.score, 2), "box": device.box}
            for device in signals.devices
        ]
    }


def _describe_gaze(signals: Signals) -> dict[str, Any]:
    return {"direction": signals.gaze, "confidence": signals.gaze_confidence}


def _build_rules(settings: ProctoringSettings, limits: Thresholds) -> tuple[_Rule, ...]:
    on = settings.detectors
    warning, critical = Severity.WARNING, Severity.CRITICAL

    def is_dark(signals: Signals) -> bool:
        return signals.brightness < limits.dark_below

    return (
        _Rule(
            "people",
            on.multiple_people,
            lambda s: _count_people(s) > 1,
            ((limits.seen_s, EventType.MULTIPLE_PEOPLE, warning),),
            lambda s: {"people": s.people, "faces": s.faces},
        ),
        _Rule(
            "devices",
            on.phones or on.laptops,
            lambda s: bool(s.devices),
            ((limits.seen_s, EventType.DEVICE, warning),),
            _describe_devices,
        ),
        _Rule(
            "no_face",
            on.no_face,
            # In the dark nobody can be seen, which is not the same as nobody there
            lambda s: _count_people(s) == 0 and not s.devices and not is_dark(s),
            ((limits.seen_s, EventType.NO_FACE, warning),),
            lambda s: {},
        ),
        _Rule(
            "hidden_face",
            on.face_not_visible,
            lambda s: s.people > 0 and s.faces == 0 and not is_dark(s),
            ((limits.hidden_face_s, EventType.FACE_NOT_VISIBLE, warning),),
            lambda s: {"people": s.people},
        ),
        _Rule(
            "head",
            on.head_turn,
            lambda s: s.head is not Direction.CENTER,
            (
                (limits.turned_s, EventType.HEAD_TURNED, warning),
                (limits.turned_long_s, EventType.HEAD_TURNED_LONG, critical),
            ),
            lambda s: {"direction": s.head},
        ),
        _Rule(
            "gaze",
            on.gaze,
            lambda s: s.gaze not in (Direction.CENTER, Direction.DOWN),
            (
                (limits.turned_s, EventType.GAZE_OFF, warning),
                (limits.turned_long_s, EventType.GAZE_OFF_LONG, critical),
            ),
            _describe_gaze,
        ),
        _Rule(
            # Everyone who types looks down, so this never becomes critical
            "gaze_down",
            on.gaze,
            lambda s: s.gaze is Direction.DOWN,
            ((limits.turned_s, EventType.GAZE_OFF, warning),),
            _describe_gaze,
        ),
        _Rule(
            "dark",
            on.low_light,
            is_dark,
            ((limits.dark_s, EventType.TOO_DARK, critical),),
            lambda s: {"brightness": round(s.brightness)},
        ),
    )


CAMERA_RULE = "camera"


class LiveRules:
    """All rules of one interview. `dump` and `load` hand them to another worker."""

    def __init__(self, settings: ProctoringSettings, *, cooldown_s: float) -> None:
        self._limits = PRESETS[settings.sensitivity]
        self._rules = [r for r in _build_rules(settings, self._limits) if r.is_on]
        self._is_camera_required = settings.is_camera_required
        self._cooldown_s = cooldown_s
        self._episodes: dict[str, _Episode] = {}
        self._last_fired: dict[str, float] = {}

    def check_picture(self, signals: Signals, at: float) -> list[Firing]:
        self._episodes.pop(CAMERA_RULE, None)
        firings: list[Firing] = []
        for rule in self._rules:
            if rule.applies(signals):
                firings += self._advance(
                    rule.name, rule.steps, at, partial(rule.describe, signals)
                )
            else:
                self._episodes.pop(rule.name, None)
        return firings

    def check_camera_off(self, at: float) -> list[Firing]:
        """Call it regularly while the candidate is there without a camera."""
        self._episodes = {
            name: episode
            for name, episode in self._episodes.items()
            if name == CAMERA_RULE
        }
        if not self._is_camera_required:
            return []
        step = (self._limits.camera_off_s, EventType.CAMERA_OFF, Severity.CRITICAL)
        return list(self._advance(CAMERA_RULE, (step,), at, dict))

    def pause(self) -> None:
        """During a pause, or without the candidate, nothing counts."""
        self._episodes.clear()

    def _advance(
        self,
        name: str,
        steps: tuple[tuple[float, EventType, Severity], ...],
        at: float,
        describe: Callable[[], dict[str, Any]],
    ) -> Iterator[Firing]:
        episode = self._episodes.setdefault(name, _Episode(since=at))
        while episode.fired < len(steps):
            seconds, kind, severity = steps[episode.fired]
            if at - episode.since < seconds:
                return
            last = self._last_fired.get(kind)
            if last is not None and at - last < self._cooldown_s:
                # When it still goes on after that, it is noted then
                return
            episode.fired += 1
            self._last_fired[kind] = at
            yield Firing(
                type=kind,
                severity=severity,
                mode=EventMode.LIVE,
                at=at,
                episode_id=episode.id,
                duration_ms=round((at - episode.since) * 1000),
                details=describe(),
            )

    def dump(self) -> dict[str, Any]:
        return {
            "episodes": {
                name: [episode.since, episode.id, episode.fired]
                for name, episode in self._episodes.items()
            },
            "last_fired": self._last_fired,
        }

    def load(self, state: dict[str, Any]) -> None:
        self._episodes = {
            name: _Episode(since=since, id=id_, fired=fired)
            for name, (since, id_, fired) in state["episodes"].items()
        }
        self._last_fired = dict(state["last_fired"])


class ScanRules:
    """The look around the room. Each kind of problem is noted at once, and once."""

    def __init__(self, settings: ProctoringSettings) -> None:
        self._detectors = settings.detectors
        self.issues: list[EventType] = []

    def check_picture(self, signals: Signals, at: float) -> list[Firing]:
        found: list[tuple[EventType, dict[str, Any]]] = []
        if self._detectors.multiple_people and _count_people(signals) > 1:
            found.append(
                (
                    EventType.SCAN_MULTIPLE_PEOPLE,
                    {"people": signals.people, "faces": signals.faces},
                )
            )
        if signals.devices:
            found.append((EventType.SCAN_DEVICE, _describe_devices(signals)))
        firings = [
            Firing(kind, Severity.WARNING, EventMode.SCAN, at, details=details)
            for kind, details in found
            if kind not in self.issues
        ]
        self.issues += [firing.type for firing in firings]
        return firings
