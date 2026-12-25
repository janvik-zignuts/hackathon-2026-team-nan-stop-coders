import json

from tests.voice_agent.gd_helpers import ARJUN, MODERATOR, NANDINI, RIYA, gd_round
from voice_agent.discussion.memory import (
    CANDIDATE,
    RECENT_TURNS,
    DiscussionMemory,
    Findings,
    FoundPoint,
    SpokenTurn,
)
from voice_agent.ids import new_id


def build() -> DiscussionMemory:
    return DiscussionMemory(gd_round(), "Rahul")


def add(memory, who, text, seconds=10.0, **options) -> SpokenTurn:
    return memory.add_turn(who, text, started_at=0, seconds=seconds, now=0, **options)


def test_points_know_their_speaker_and_who_answered():
    memory = build()
    first = add(memory, NANDINI, "Offices are expensive.")
    memory.add_findings(first, Findings([FoundPoint("offices are expensive", "for")]))
    second = add(memory, CANDIDATE, "But teams learn faster together.")
    memory.add_findings(
        second,
        Findings([FoundPoint("teams learn faster together", "against")], ["p1"]),
    )
    assert memory.points[0].speaker_id == NANDINI
    assert memory.points[0].rebutted_by == [CANDIDATE]
    assert memory.answered_by_candidate == ["p1"]
    assert memory.points[1].side == "against"


def test_nobody_answers_their_own_point_and_none_is_kept_twice():
    memory = build()
    turn = add(memory, NANDINI, "Offices are expensive.")
    memory.add_findings(turn, Findings([FoundPoint("offices are expensive", "for")]))
    memory.add_findings(
        turn, Findings([FoundPoint("Offices are very expensive", "for")], ["p1", "p9"])
    )
    assert len(memory.points) == 1
    assert memory.points[0].rebutted_by == []


def test_the_devils_advocate_argues_against_the_leading_side():
    memory = build()
    assert memory.side_of(RIYA) == "neutral"
    turn = add(memory, NANDINI, "Offices are expensive.")
    memory.add_findings(turn, Findings([FoundPoint("offices are expensive", "for")]))
    assert memory.side_of(RIYA) == "against"
    assert memory.side_of(NANDINI) == "for"
    assert memory.side_of(ARJUN) == "against"


def test_open_questions_close_when_answered():
    memory = build()
    add(memory, NANDINI, "Would you travel two hours each day, Arjun?")
    assert [(t.from_id, t.to_id) for t in memory.threads] == [(NANDINI, ARJUN)]
    add(memory, RIYA, "That is a fair question.")
    assert memory.threads
    add(memory, ARJUN, "No, I would move closer.")
    assert not memory.threads


def test_shares_leave_out_the_moderator():
    memory = build()
    add(memory, MODERATOR, "Welcome.", seconds=100)
    add(memory, NANDINI, "One.", seconds=30)
    add(memory, CANDIDATE, "Two.", seconds=10)
    assert memory.share(CANDIDATE) == 25


def test_interruptions_are_counted_for_both():
    memory = build()
    add(memory, NANDINI, "Offices are", interrupted_by=ARJUN)
    assert memory.stats[NANDINI].interruptions_received == 1
    assert memory.stats[ARJUN].interruptions_made == 1


def test_what_was_cut_off_can_be_finished_later():
    memory = build()
    planned = "Offices are expensive. And people lose two hours in traffic each day."
    memory.keep_unfinished(NANDINI, planned, "Offices are expensive.")
    assert memory.unfinished[NANDINI].startswith("And people lose")
    memory.keep_unfinished(ARJUN, "One two three.", "One two")
    assert ARJUN not in memory.unfinished


def test_repeated_arguments_are_noticed():
    memory = build()
    add(memory, NANDINI, "Companies save a lot of money without large city offices.")
    assert memory.repeats(
        ARJUN, "Companies save lots of money without large city offices."
    )
    assert not memory.repeats(ARJUN, "New people learn slower when nobody sits nearby.")


def test_only_older_turns_are_summarised():
    memory = build()
    for number in range(RECENT_TURNS + 3):
        add(memory, NANDINI if number % 2 else ARJUN, f"Turn {number}.")
    assert [turn.number for turn in memory.turns_to_summarise()] == [0, 1, 2]
    memory.summarised = 3
    assert memory.turns_to_summarise() == []


def test_a_saved_memory_is_the_same():
    memory = build()
    for number in range(12):
        turn = add(memory, (NANDINI, CANDIDATE)[number % 2], f"Turn {number}.")
    memory.add_findings(turn, Findings([FoundPoint("travel takes time", "for")]))
    memory.summary = "So far."
    other = build()
    other.restore(json.loads(json.dumps(memory.snapshot())))
    assert other.recent() == memory.recent()
    assert len(other.turns) == 12
    assert other.points == memory.points
    assert other.stats == memory.stats
    assert other.turns_to_summarise() == []


def test_the_summary_holds_the_facts():
    memory = build()
    first = add(memory, NANDINI, "Offices are expensive.", seconds=30)
    memory.add_findings(first, Findings([FoundPoint("offices are expensive", "for")]))
    second = add(memory, CANDIDATE, "Not in small towns.", seconds=10)
    memory.add_findings(
        second, Findings([FoundPoint("small towns are cheap", "against")], ["p1"])
    )
    record = memory.describe(
        duration_s=600,
        has_finished=True,
        invites=2,
        unanswered_invites=1,
        muted_reminders=0,
        candidate_summarised=True,
    )
    shares = {one.speaker_id: one.share for one in record.speakers}
    assert (shares[NANDINI], shares[CANDIDATE]) == (75, 25)
    assert [p.label for p in record.candidate_points] == ["small towns are cheap"]
    assert [p.label for p in record.responded_to] == ["offices are expensive"]


def test_the_ledger_leads_to_the_lines_of_the_transcript():
    memory = build()
    a, b, c = new_id(), new_id(), new_id()
    first = add(memory, NANDINI, "Offices are expensive.", record_id=a)
    memory.add_findings(first, Findings([FoundPoint("offices are expensive", "for")]))
    second = add(memory, CANDIDATE, "Not in small towns.", record_id=b)
    memory.add_findings(
        second, Findings([FoundPoint("small towns are cheap", "against")], ["p1"])
    )
    third = add(memory, CANDIDATE, "Small towns are cheap. I like tea.", record_id=c)
    memory.add_findings(
        third,
        Findings([FoundPoint("small towns are very cheap", "against")]),
    )
    memory.add_findings(third, Findings(is_off_topic=True))
    # A crash must not lose any of it
    other = build()
    other.restore(json.loads(json.dumps(memory.snapshot())))
    record = other.list_points()
    assert [(p.speaker_id, p.line_id) for p in record.points] == [
        (NANDINI, a),
        (CANDIDATE, b),
    ]
    assert [(x.point_id, x.speaker_id, x.line_id) for x in record.answers] == [
        ("p1", CANDIDATE, b)
    ]
    assert [repeat.line_id for repeat in record.repeats] == [c]
    assert record.off_topic_line_ids == [c]
