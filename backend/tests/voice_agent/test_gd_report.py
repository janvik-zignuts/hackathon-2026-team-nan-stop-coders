"""The report of a call with a group discussion."""

from typing import Any

from voice_agent.report import render


def _events() -> list[dict[str, Any]]:
    def mark(name: str, at: float, **values: Any) -> dict[str, Any]:
        return {"name": name, "at": at, **values}

    return [
        mark("settings", 0, eot_threshold=0.7),
        mark("agent_state", 1, state="speaking"),
        mark("agent_state", 10, state="listening"),
        mark("gd_gap", 10.4, gap_ms=400),
        mark("gd_prepared_used", 10.4, is_ready=True),
        mark("agent_state", 10.4, state="speaking"),
        mark("candidate_state", 15.0, state="speaking"),
        mark("gd_stopped", 15.2, by="candidate"),
        mark("agent_state", 15.25, state="listening"),
        mark("stt", 20.0, event="end_of_turn", confidence=0.9),
        mark("turn", 20.0, ended_at=19.6, words=12),
        mark("gd_prepared_unused", 20.0, reason="changed"),
        mark("gd_not_prepared", 20.0, purpose="respond_to_candidate"),
        mark("agent_state", 20.8, state="speaking"),
        mark(
            "gd_ended",
            60,
            reason=None,
            speaking_s={"candidate": 25.0, "Nandini": 75.0},
            invites=2,
            unanswered_invites=1,
            muted_reminders=1,
            cut_ins=1,
        ),
    ]


def test_the_discussion_has_its_own_targets() -> None:
    text = render(_events())
    rows = {line.split("  ")[0]: line.split() for line in text.splitlines()}
    assert rows["silence between AI turns, median ms"][-4:] == [
        "400",
        "<=",
        "500",
        "pass",
    ]
    assert "800" in rows["candidate's end -> AI audio, median ms"]
    assert "250" in rows["candidate's sound -> AI silent, longest ms"]
    assert "50" in rows["turns that were prepared, %"]
    assert rows["Nandini"][-1] == "75%"
    assert "told that they are on mute: 1" in text
    # There was no interview, so nothing is said about one
    assert "Decisions" not in text


def test_the_interview_after_it_is_reported_apart() -> None:
    later = [
        {"name": "hand_over", "at": 61.0},
        {"name": "turn", "at": 70.0, "ended_at": 69.5, "words": 5},
        {"name": "agent_state", "at": 70.5, "state": "speaking"},
    ]
    text = render([*_events(), *later])
    turns = text.split("== Turns (ms)\n")[1].split("\n\n")[0].splitlines()
    assert len(turns) == 2
    assert "== Group discussion: targets" in text


def test_a_call_without_a_discussion_does_not_mention_one() -> None:
    assert "Group discussion" not in render(
        [{"name": "settings", "at": 0.0}, {"name": "ended", "at": 1.0, "reason": "x"}]
    )
