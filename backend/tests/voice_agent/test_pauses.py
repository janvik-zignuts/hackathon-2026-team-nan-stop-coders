from voice_agent.agents import Pauses
from voice_agent.speech_to_text import find_pauses


def test_pauses_between_the_words():
    words = [
        {"word": "I", "start": 0.0, "end": 0.2},
        {"word": "think", "start": 0.7, "end": 1.0},
        {"word": "so", "start": 3.5, "end": 3.7},
    ]
    assert find_pauses(words) == Pauses(longest_ms=2500, long=1)
    assert find_pauses(words[:1]) == Pauses(longest_ms=0, long=0)


def test_missing_times_are_not_no_pause():
    assert find_pauses([]) is None
    assert find_pauses([{"word": "I"}, {"word": "think"}]) is None
