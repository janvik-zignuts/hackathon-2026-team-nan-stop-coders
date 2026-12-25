"""Finds a second voice in the candidate's own speaking time. Pure functions."""

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass

from src.deepgram.schemas import SpokenWord
from src.recordings.constants import (
    MIN_OTHER_SPEAKER_SECONDS,
    MIN_OTHER_SPEAKER_TIMES,
    MIN_SPEAKER_CONFIDENCE,
    TURN_MARGIN_SECONDS,
)


@dataclass(frozen=True)
class Span:
    """Seconds from the start of the recording."""

    start: float
    end: float


@dataclass(frozen=True)
class OtherVoice:
    first_at: float
    seconds: float
    times: int
    confidence: int


def find_other_voices(
    words: Sequence[SpokenWord], candidate: Sequence[Span], agents: Sequence[Span]
) -> list[OtherVoice]:
    """Voices besides the main one while the candidate was speaking.

    The interviewers are in the same recording. Their speaking times are known exactly,
    so words inside them never count: neither the AI voices nor their echo.
    """

    def is_inside(word: SpokenWord, spans: Sequence[Span], margin: float) -> bool:
        return any(
            span.start - margin <= word.start and word.end <= span.end + margin
            for span in spans
        )

    turns: dict[int, set[int]] = defaultdict(set)
    seconds: dict[int, float] = defaultdict(float)
    confidences: dict[int, list[float]] = defaultdict(list)
    first: dict[int, float] = {}
    for word in words:
        if word.speaker_confidence < MIN_SPEAKER_CONFIDENCE or is_inside(
            word, agents, TURN_MARGIN_SECONDS
        ):
            continue
        for index, span in enumerate(candidate):
            if is_inside(word, [span], 0):
                turns[word.speaker].add(index)
                seconds[word.speaker] += word.end - word.start
                confidences[word.speaker].append(word.speaker_confidence)
                first.setdefault(word.speaker, word.start)
                break
    if not seconds:
        return []
    main = max(seconds, key=lambda speaker: seconds[speaker])
    return [
        OtherVoice(
            first_at=first[speaker],
            seconds=round(total, 1),
            times=len(turns[speaker]),
            confidence=round(
                100 * sum(confidences[speaker]) / len(confidences[speaker])
            ),
        )
        for speaker, total in seconds.items()
        if speaker != main
        and total >= MIN_OTHER_SPEAKER_SECONDS
        and len(turns[speaker]) >= MIN_OTHER_SPEAKER_TIMES
    ]
