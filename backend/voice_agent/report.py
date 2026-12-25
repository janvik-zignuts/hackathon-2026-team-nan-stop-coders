"""Shows where the time went in an interview: `python -m voice_agent.report [file]`.

Without a file, it reads the latest timeline. The output holds nothing that was said.
"""

import json
import statistics
import sys
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from voice_agent.config import get_agent_settings
from voice_agent.timeline import FILE_PREFIX, LOG_PREFIX

Event = dict[str, Any]
Cell = str | int | float | None


@dataclass
class TurnRow:
    """The stages of one reply, in milliseconds."""

    number: int
    # From the candidate's last sound to the first sound of the agent
    felt: int | None = None
    # From the end of the turn, as Flux reported it
    reply: int | None = None
    wait_for_end: int | None = None
    hand_over: int | None = None
    decision: int | None = None
    speech: int | None = None
    voice_first_byte: int | None = None
    source: str = ""
    outcome: str = ""
    # The candidate made a sound before the agent spoke, so the agent held back
    held_back: bool = False


STAGES = {
    "felt": "last sound -> agent audio",
    "reply": "Flux end of turn -> agent audio",
    "wait_for_end": "last sound -> Flux end of turn",
    "hand_over": "Flux end of turn -> our code",
    "decision": "waiting for the decision",
    "speech": "decision -> agent audio",
    "voice_first_byte": "of which: voice first byte",
}


def load(path: Path) -> list[Event]:
    """Reads a timeline file, or a saved server log. Of a log, only the last interview."""
    events: list[Event] = []
    for line in path.read_text().splitlines():
        _, prefix, logged = line.partition(LOG_PREFIX)
        text = logged if prefix else line
        if not text.startswith("{"):
            continue
        try:
            event, _ = json.JSONDecoder().raw_decode(text)
        except ValueError:
            continue
        if event.get("name") == "settings":
            events = []
        if "name" in event and "at" in event:
            events.append(event)
    return events


def build_turns(events: Sequence[Event]) -> list[TurnRow]:
    positions = [i for i, event in enumerate(events) if event["name"] == "turn"]
    return [
        _build_turn(number, events, start, end)
        for number, (start, end) in enumerate(
            # Not strict: without any turn there is still the end
            zip(positions, [*positions[1:], len(events)], strict=False),
            1,
        )
    ]


def _build_turn(number: int, events: Sequence[Event], start: int, end: int) -> TurnRow:
    turn, window = events[start], events[start:end]
    row = TurnRow(number)
    flux_end = _last(events[:start], "stt", event="end_of_turn")
    # Flux is missing when a turn ended in another way
    ended_at = flux_end["at"] if flux_end else turn["at"]
    row.wait_for_end = _ms(turn["ended_at"], ended_at)
    row.hand_over = _ms(ended_at, turn["at"])

    decisions = [event for event in window if event["name"] == "decision"]
    if decisions:
        row.decision = sum(event["elapsed_ms"] for event in decisions)
        last = decisions[-1]
        row.outcome = f"{last['category']}/{last['action']}"
        row.source = last["source"]
        if last["early"]:
            row.source += ", early"
        if last["source"] == "fallback":
            row.outcome += " TIMEOUT" if last["timed_out"] else " FAILED"
    if _first(window, "filler"):
        row.outcome = "filler, no reply"
        return row
    audio = _first(window, "agent_state", state="speaking")
    if audio is None:
        row.outcome = f"{row.outcome} (no reply before the next turn)".strip()
        return row

    audio_at = audio["at"]
    row.held_back = any(
        event["name"] == "candidate_state"
        and event["state"] == "speaking"
        and event["at"] < audio_at
        for event in window
    )
    if row.held_back:
        row.outcome += " (candidate made a sound first)"
    row.felt = _ms(turn["ended_at"], audio_at)
    row.reply = _ms(ended_at, audio_at)
    if decisions:
        row.speech = _ms(decisions[-1]["at"], audio_at)
    voices = [
        event
        for event in events[start:]
        if event["name"] == "tts"
        and event["first_audio_at"] is not None
        and turn["at"] <= event["started_at"] <= audio_at
    ]
    if voices:
        row.voice_first_byte = _ms(voices[0]["started_at"], voices[0]["first_audio_at"])
    return row


def render(events: Sequence[Event]) -> str:
    discussion, interview = _split(events)
    sections = [("Settings", _settings(events))]
    if discussion:
        sections += _discussion_sections(discussion)
    if interview:
        sections += _interview_sections(interview)
    return "\n\n".join(f"== {title}\n{body}" for title, body in sections)


def _split(events: Sequence[Event]) -> tuple[Sequence[Event], Sequence[Event]]:
    """The group discussion and the interview after it. Each has its own targets."""
    if not any(event["name"].startswith("gd_") for event in events):
        return [], events
    position = next(
        (n for n, event in enumerate(events) if event["name"] == "hand_over"),
        len(events),
    )
    settings = [event for event in events[:position] if event["name"] == "settings"]
    interview = events[position:]
    return events[:position], [*settings, *interview] if interview else []


def _discussion_sections(events: Sequence[Event]) -> list[tuple[str, str]]:
    return [
        ("Group discussion: targets", _gd_targets(events)),
        ("Group discussion: who spoke", _gd_speakers(events)),
        ("Group discussion: the candidate", _gd_candidate(events)),
        ("Group discussion: prepared turns", _gd_prepared(events)),
        ("Group discussion: usage", _gd_usage(events)),
    ]


def _gd_targets(events: Sequence[Event]) -> str:
    gaps = [event["gap_ms"] for event in events if event["name"] == "gd_gap"]
    _, _, gap_median, gap_p95, _ = _summary(gaps)
    replies = [turn.reply for turn in build_turns(events) if turn.reply is not None]
    _, _, reply_median, _, _ = _summary(replies)
    stops = _gd_stops(events)
    _, _, stop_median, _, stop_max = _summary(stops)
    used, _, spoken = _gd_hits(events)
    checks: list[tuple[str, int, Cell, float]] = [
        ("silence between AI turns, median ms", len(gaps), gap_median, 500),
        ("silence between AI turns, p95 ms", len(gaps), gap_p95, 900),
        ("candidate's end -> AI audio, median ms", len(replies), reply_median, 1000),
        ("candidate's sound -> AI silent, median ms", len(stops), stop_median, 300),
        ("candidate's sound -> AI silent, longest ms", len(stops), stop_max, 300),
    ]
    rows: list[list[Cell]] = [
        [name, count, value, f"<= {limit:.0f}", _passes(value, limit)]
        for name, count, value, limit in checks
    ]
    share = round(100 * used / spoken) if spoken else None
    result = "no data" if share is None else "pass" if share >= 50 else "FAIL"
    rows.append(["turns that were prepared, %", spoken, share, ">= 50", result])
    return _table(["target", "n", "measured", "limit", "result"], rows)


def _gd_stops(events: Sequence[Event]) -> list[int]:
    """How long an AI still spoke, each time the candidate came in."""
    stops: list[int] = []
    for position, event in enumerate(events):
        if event["name"] != "gd_stopped" or event["by"] != "candidate":
            continue
        speaking = _last(events[:position], "agent_state", state="speaking")
        sound = _last(events[:position], "candidate_state", state="speaking")
        if speaking is None:
            continue
        # A sound from before the AI began is not what stopped it
        began = event["at"]
        if sound is not None and sound["at"] > speaking["at"]:
            began = sound["at"]
        silent = next(
            (
                other
                for other in events
                if other["name"] == "agent_state"
                and other["state"] != "speaking"
                and other["at"] >= began
            ),
            None,
        )
        if silent is not None:
            stops.append(_ms(began, silent["at"]))
    return stops


def _gd_hits(events: Sequence[Event]) -> tuple[int, int, int]:
    """Turns that were prepared, those of them with sound, and all written turns."""
    used = [event for event in events if event["name"] == "gd_prepared_used"]
    missed = sum(event["name"] == "gd_not_prepared" for event in events)
    return len(used), sum(e["is_ready"] for e in used), len(used) + missed


def _gd_speakers(events: Sequence[Event]) -> str:
    ended = _first(events, "gd_ended")
    if ended is None:
        return "The discussion did not come to its end"
    seconds: dict[str, float] = ended["speaking_s"]
    total = sum(seconds.values())
    rows: list[list[Cell]] = [
        [name, round(value), f"{100 * value / total:.0f}%" if total else None]
        for name, value in sorted(seconds.items(), key=lambda item: -item[1])
    ]
    return _table(["speaker", "seconds", "share"], rows)


def _gd_candidate(events: Sequence[Event]) -> str:
    turns = sum(event["name"] == "turn" for event in events)
    stopped = sum(event["name"] == "gd_stopped" for event in events)
    lines = [f"turns: {turns}", f"stopped an AI: {stopped} times"]
    if ended := _first(events, "gd_ended"):
        lines += [
            (
                f"invited: {ended['invites']}, of which without an answer: "
                f"{ended['unanswered_invites']}"
            ),
            f"told that they are on mute: {ended['muted_reminders']}",
            f"all interruptions between speakers: {ended['cut_ins']}",
        ]
    return "\n".join(lines)


def _gd_prepared(events: Sequence[Event]) -> str:
    started = sum(event["name"] == "gd_prepared" for event in events)
    used, ready, spoken = _gd_hits(events)
    reasons = Counter(
        event["reason"] for event in events if event["name"] == "gd_prepared_unused"
    )
    lines = [
        (
            f"prepared: {started}, used: {used} of {spoken} turns, "
            f"with sound at once: {ready}"
        ),
        "not used: " + (", ".join(f"{k} {v}" for k, v in reasons.items()) or "none"),
    ]
    for name, meaning in (
        ("gd_rewrite", "written again, because it repeated something"),
        ("gd_fallback", "fixed line, because the model gave nothing usable"),
    ):
        lines.append(f"{meaning}: {sum(event['name'] == name for event in events)}")
    return "\n".join(lines)


def _gd_usage(events: Sequence[Event]) -> str:
    usage = [e for e in events if e["name"] == "llm_usage"]
    voices = [e for e in events if e["name"] == "gd_tts"]
    tokens = {
        name: sum(e[f"{name}_tokens"] or 0 for e in usage)
        for name in ("input", "cached", "output")
    }
    return (
        f"OpenAI: {len(usage)} turns, {tokens['input']} tokens in "
        f"({tokens['cached']} cached), {tokens['output']} out\n"
        f"Deepgram: {len(voices)} speeches, "
        f"{sum(e['characters'] for e in voices)} characters, also unused ones"
    )


def _interview_sections(events: Sequence[Event]) -> list[tuple[str, str]]:
    turns = build_turns(events)
    return [
        ("Turns (ms)", _turns(turns)),
        ("Stages (ms)", _stages(turns)),
        ("Targets", _targets(events, turns)),
        ("OpenAI calls", _openai_calls(events)),
        ("Early start", _early_calls(events)),
        ("Voices", _voices(events)),
        ("Decisions", _decisions(events)),
        ("End of turn (Flux)", _flux(events)),
        ("Silence prompts", _silences(events)),
        ("Said that it cannot hear clearly", _unclear(events)),
        ("Handovers", _handovers(events)),
    ]


def _settings(events: Sequence[Event]) -> str:
    found = _first(events, "settings") or {}
    ended = _first(events, "ended")
    lines = [f"{k}: {v}" for k, v in found.items() if k not in ("name", "at")]
    lines.append(f"ended: {ended['reason'] if ended else 'no, the run was cut off'}")
    if closed := _first(events, "session_closed"):
        lines.append(f"the session closed early: {closed['reason']}")
    return "\n".join(lines)


def _turns(turns: Sequence[TurnRow]) -> str:
    return _table(
        ["turn", *STAGES, "decided by", "outcome"],
        [
            [t.number, *(getattr(t, stage) for stage in STAGES), t.source, t.outcome]
            for t in turns
        ],
    )


def _stages(turns: Sequence[TurnRow]) -> str:
    rows: list[list[Cell]] = []
    for stage, meaning in STAGES.items():
        values = [v for t in turns if (v := getattr(t, stage)) is not None]
        rows.append([stage, *_summary(values), meaning])
    return _table(["stage", "n", "average", "median", "p95", "max", "meaning"], rows)


def _openai_calls(events: Sequence[Event]) -> str:
    starts = [event for event in events if event["name"] == "llm_start"]
    first_bytes = {e["call"]: e for e in events if e["name"] == "llm_first_byte"}
    ends = {e["call"]: e for e in events if e["name"] == "llm_end"}
    rows: list[list[Cell]] = []
    for purpose in ("turn", "probe", "warm_up", "connection"):
        calls = [call for call in starts if call["purpose"] == purpose]
        if not calls:
            continue
        # A call that was cancelled has no first byte, but still tells about connecting
        seen = [first_bytes.get(c["call"]) or ends.get(c["call"]) or {} for c in calls]
        answered = [
            (call, first_bytes[call["call"]])
            for call in calls
            if call["call"] in first_bytes
        ]
        waits = [_ms(call["at"], first["at"]) for call, first in answered]
        usage = [
            event
            for event in events
            if event["name"] == "llm_usage" and event["purpose"] == purpose
        ]
        rows.append(
            [
                purpose,
                len(calls),
                len(calls) - len(answered),
                ", ".join(sorted({str(call["model"]) for call in calls})),
                ", ".join(sorted({str(call["effort"]) for call in calls})),
                sum(bool(item.get("new_connection")) for item in seen),
                _median([item.get("connect_ms") for item in seen]),
                _median(waits),
                _median([_number(first["server_ms"]) for _, first in answered]),
                _median([event["input_tokens"] for event in usage]),
                _median([event["cached_tokens"] for event in usage]),
                _median([event["output_tokens"] for event in usage]),
            ]
        )
    return _table(
        [
            "call",
            "n",
            "no answer",
            "model",
            "effort",
            "new conn.",
            "connect ms",
            "first byte ms",
            "OpenAI's own ms",
            "tokens in",
            "cached",
            "tokens out",
        ],
        rows,
    )


def _targets(events: Sequence[Event], turns: Sequence[TurnRow]) -> str:
    replies = [turn.reply for turn in turns if turn.reply is not None]
    _, _, median, p95, _ = _summary(replies)
    gaps = [gap for _, gap in _handover_gaps(events) if gap is not None]
    decisions = [event for event in events if event["name"] == "decision"]
    fallbacks = _fallbacks(decisions) / len(decisions) * 100 if decisions else None
    prompts: Counter[int] = Counter()
    question = 0
    for event in events:
        question += event["name"] == "ask"
        prompts[question] += event.get("action") == "offer to repeat"
    checks: list[tuple[str, Cell, float]] = [
        ("reply, median ms", median, 1000),
        ("reply, p95 ms", p95, 1600),
        ("longest handover ms", max(gaps, default=None), 1200),
        ("replies without the model's decision, %", fallbacks, 2),
        ("silence prompts on one question", max(prompts.values(), default=0), 1),
    ]
    rows: list[list[Cell]] = [
        [
            name,
            None if value is None else round(float(value)),
            limit,
            _passes(value, limit),
        ]
        for name, value, limit in checks
    ]
    table = _table(["target", "measured", "at most", "result"], rows)
    quiet = [t.reply for t in turns if t.reply is not None and not t.held_back]
    if len(quiet) == len(replies):
        return table
    _, _, quiet_median, quiet_p95, _ = _summary(quiet)
    return (
        f"{table}\nOnly the {len(quiet)} of {len(replies)} replies where the candidate "
        f"stayed quiet: median {quiet_median} ms, p95 {quiet_p95} ms"
    )


def _passes(value: Cell, limit: float) -> str:
    if value is None:
        return "no data"
    return "pass" if float(value) <= limit else "FAIL"


def _fallbacks(decisions: Sequence[Event]) -> int:
    return sum(event["source"] == "fallback" for event in decisions)


def _early_calls(events: Sequence[Event]) -> str:
    started = sum(event["name"] == "early_call" for event in events)
    used = [event["ahead_ms"] for event in events if event["name"] == "early_call_used"]
    unused = Counter(
        event["reason"] for event in events if event["name"] == "early_call_unused"
    )
    lines = [f"Started early: {started}, used: {len(used)}"]
    if used:
        lines.append(f"Head start of the used ones: {_median(used)} ms (median)")
    reasons = ", ".join(f"{reason} {n}" for reason, n in unused.items())
    extra = f"Extra calls: {started - len(used)}"
    lines.append(f"{extra} ({reasons})" if reasons else extra)
    return "\n".join(lines)


def _voices(events: Sequence[Event]) -> str:
    rows: list[list[Cell]] = []
    used = [event for event in events if event["name"] == "tts"]
    warmed = [event for event in events if event["name"] == "voice_warmed"]
    for agent in sorted({event["agent"] for event in [*used, *warmed]}):
        speeches = [event for event in used if event["agent"] == agent]
        warm_ups = [event for event in warmed if event["agent"] == agent]
        rows.append(
            [
                agent,
                len(speeches),
                sum(event["new_connection"] for event in speeches),
                _median([e["connect_ms"] for e in speeches if e["new_connection"]]),
                _median(
                    [
                        _ms(e["started_at"], e["first_audio_at"])
                        for e in speeches
                        if e["first_audio_at"] is not None
                    ]
                ),
                len(warm_ups),
                sum(event["reconnect"] for event in warm_ups),
            ]
        )
    return _table(
        [
            "agent",
            "speeches",
            "new conn. while speaking",
            "connect ms",
            "first byte ms",
            "opened early",
            "of which reopened",
        ],
        rows,
    )


def _decisions(events: Sequence[Event]) -> str:
    decisions = [event for event in events if event["name"] == "decision"]
    total = len(decisions)
    timeouts = sum(event["timed_out"] for event in decisions)
    failures = _fallbacks(decisions) - timeouts
    lines = [f"Decisions: {total}, timeouts: {timeouts}, other failures: {failures}"]
    if total:
        lines[0] += f" ({(timeouts + failures) / total:.0%} fell back)"
    for field in ("source", "category", "action", "verdict"):
        counts = Counter(event[field] for event in decisions)
        lines.append(
            f"{field}: " + (", ".join(f"{k} {v}" for k, v in counts.most_common()))
        )
    overruled = sum(event["name"] == "overruled" for event in events)
    lines.append(f"Follow-ups that the orchestrator refused: {overruled}")
    fixed = sum(event["name"] == "fixed_acknowledgement" for event in events)
    lines.append(f"Acknowledgements replaced by a fixed line: {fixed}")
    asked = Counter(event["source"] for event in events if event["name"] == "ask")
    lines.append("asked: " + ", ".join(f"{k} {v}" for k, v in asked.items()))
    spoken = Counter(event["kind"] for event in events if event["name"] == "speak")
    lines.append(
        "said the question again: "
        + (", ".join(f"{k} {v}" for k, v in spoken.items()) or "never")
    )
    return "\n".join(lines)


def _flux(events: Sequence[Event]) -> str:
    flux = [event for event in events if event["name"] == "stt"]
    counts = Counter(event["event"] for event in flux)
    lines = [
        ", ".join(
            f"{name}: {counts[name]}"
            for name in ("start_of_turn", "eager_end", "resumed", "end_of_turn")
        )
    ]
    gains: list[int] = []
    eager: Event | None = None
    for event in flux:
        if event["event"] == "eager_end":
            eager = event
        elif event["event"] == "end_of_turn" and eager is not None:
            gains.append(_ms(eager["at"], event["at"]))
        if event["event"] != "eager_end":
            eager = None
    if gains:
        lines.append(
            f"The early signal came {_median(gains)} ms (median) before the end, "
            f"in {len(gains)} of {counts['end_of_turn']} turns"
        )
    threshold = (_first(events, "settings") or {}).get("eot_threshold")
    ends = [event for event in flux if event["event"] == "end_of_turn"]
    known = [event for event in ends if event["confidence"] is not None]
    if threshold is not None and known:
        # Below the threshold, only the maximum wait can have ended the turn
        waited = sum(event["confidence"] < threshold for event in known)
        lines.append(
            f"Ended by the maximum wait, not by the threshold: {waited} of {len(known)}"
        )
    return "\n".join(lines)


def _unclear(events: Sequence[Event]) -> str:
    return f"{sum(event['name'] == 'unclear_speech' for event in events)} times"


def _silences(events: Sequence[Event]) -> str:
    rows: list[list[Cell]] = []
    question = 0
    start = events[0]["at"] if events else 0
    for position, event in enumerate(events):
        if event["name"] == "ask":
            question += 1
        if event["name"] != "silence":
            continue
        before, now = events[:position], event["at"]
        action = _first(events[position:], "silence_action")
        heard = _last(before, "candidate_state")
        flux = _last(before, "stt")
        agent = _last(before, "agent_state", state="speaking")
        agent_end = None
        if agent is not None:
            after = events[events.index(agent) + 1 : position]
            agent_end = next((e for e in after if e["name"] == "agent_state"), None)
        rows.append(
            [
                _clock(now - start),
                question,
                action["action"] if action else None,
                event["waited_s"],
                event["limit_s"],
                round(now - agent_end["at"], 1) if agent_end else None,
                f"{heard['state']} {now - heard['at']:.1f} s ago" if heard else "never",
                event["since_words_s"],
                # Flux heard speech and has not ended the turn
                "yes" if flux and flux["event"] != "end_of_turn" else "no",
            ]
        )
    if not rows:
        return "None"
    return _table(
        [
            "time",
            "question",
            "action",
            "waited s",
            "limit s",
            "after agent audio s",
            "candidate",
            "after words s",
            "open turn",
        ],
        rows,
    )


def _handovers(events: Sequence[Event]) -> str:
    rows: list[list[Cell]] = [[name, gap] for name, gap in _handover_gaps(events)]
    return _table(["to", "silence ms"], rows) if rows else "None"


def _handover_gaps(events: Sequence[Event]) -> list[tuple[str, int | None]]:
    gaps: list[tuple[str, int | None]] = []
    for position, event in enumerate(events):
        if event["name"] != "handoff":
            continue
        speaking = _first(events[position:], "agent_state", state="speaking")
        # Without a line before the handover, the wait starts with the candidate's turn
        quiet = max(
            (
                e["at"]
                for e in events[:position]
                if e["name"] == "turn"
                or (e["name"] == "agent_state" and e["state"] != "speaking")
            ),
            default=event["at"],
        )
        gap = _ms(quiet, speaking["at"]) if speaking else None
        gaps.append((event["to"], gap))
    return gaps


# Helpers


def _first(events: Iterable[Event], name: str, **values: object) -> Event | None:
    return next(
        (
            event
            for event in events
            if event["name"] == name
            and all(event.get(key) == value for key, value in values.items())
        ),
        None,
    )


def _last(events: Sequence[Event], name: str, **values: object) -> Event | None:
    return _first(reversed(events), name, **values)


def _ms(start: float, end: float) -> int:
    return round((end - start) * 1000)


def _number(text: str | None) -> int | None:
    return int(text) if text is not None and text.isdigit() else None


def _median(values: Iterable[float | None]) -> int | None:
    known = [value for value in values if value is not None]
    return round(statistics.median(known)) if known else None


def _summary(values: Sequence[int]) -> list[Cell]:
    if not values:
        return [0, None, None, None, None]
    ordered = sorted(values)
    p95 = ordered[-(-95 * len(ordered) // 100) - 1]
    average = round(statistics.mean(ordered))
    return [len(ordered), average, _median(ordered), p95, ordered[-1]]


def _clock(seconds: float) -> str:
    return f"{int(seconds) // 60:02}:{int(seconds) % 60:02}"


def _table(headers: Sequence[str], rows: Sequence[Sequence[Cell]]) -> str:
    cells = [
        list(headers),
        *(["-" if cell is None else str(cell) for cell in row] for row in rows),
    ]
    widths = [max(len(row[i]) for row in cells) for i in range(len(headers))]
    return "\n".join(
        "  ".join(
            cell.ljust(width) for cell, width in zip(row, widths, strict=True)
        ).rstrip()
        for row in cells
    )


def main(arguments: Sequence[str]) -> None:
    if arguments:
        path = Path(arguments[0])
    else:
        folder = Path(get_agent_settings().RECORDER_DIR)
        # The names start with the time, so the last one is the latest
        found = sorted(folder.glob(f"{FILE_PREFIX}*.jsonl"))
        if not found:
            raise SystemExit(f"No timeline in {folder}. Run an interview first.")
        path = found[-1]
    print(f"{path}\n\n{render(load(path))}")


if __name__ == "__main__":
    main(sys.argv[1:])
