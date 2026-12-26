"""Deepgram Flux, with the turn events that LiveKit does not pass on."""

import itertools
from typing import Any, Protocol

from livekit.agents import (
    DEFAULT_API_CONNECT_OPTIONS,
    NOT_GIVEN,
    APIConnectOptions,
    NotGivenOr,
)
from livekit.plugins import deepgram

from voice_agent.agents import Pauses
from voice_agent.timeline import Timeline

TURN_EVENTS = {
    "StartOfTurn": "start_of_turn",
    "EagerEndOfTurn": "eager_end",
    "TurnResumed": "resumed",
    "EndOfTurn": "end_of_turn",
}
LONG_PAUSE_S = 2.0


def find_pauses(words: list[dict[str, Any]]) -> Pauses | None:
    """None when the times are missing, which is not the same as no pause."""
    if not words or any(
        word.get("start") is None or word.get("end") is None for word in words
    ):
        return None
    gaps = [
        max(0.0, after["start"] - word["end"])
        for word, after in itertools.pairwise(words)
    ]
    return Pauses(
        longest_ms=round(1000 * max(gaps, default=0.0)),
        long=sum(gap >= LONG_PAUSE_S for gap in gaps),
    )


def measure_words(words: list[dict[str, Any]]) -> float | None:
    """Seconds from the first word to the end of the last one."""
    if not words:
        return None
    start, end = words[0].get("start"), words[-1].get("end")
    if start is None or end is None:
        return None
    return max(0.0, end - start)


class TurnListener(Protocol):
    """Hears about the candidate's turn before LiveKit reports it as finished."""

    def on_turn_started(self) -> None: ...

    def on_early_end(self, text: str) -> None: ...

    def on_turn_resumed(self) -> None: ...

    def on_turn_ended(self) -> None: ...


class FluxSTT(deepgram.STTv2):
    """Overriding `Agent.stt_node` instead would reconnect Flux at every handover."""

    def __init__(
        self,
        *,
        timeline: Timeline,
        listener: TurnListener | None = None,
        **options: Any,
    ) -> None:
        super().__init__(**options)
        self._listener = listener
        self._timeline = timeline
        # Of the turn that ended last
        self.last_pauses: Pauses | None = None
        self.last_words_s: float | None = None

    def stream(
        self,
        *,
        language: NotGivenOr[str] = NOT_GIVEN,
        conn_options: APIConnectOptions = DEFAULT_API_CONNECT_OPTIONS,
    ) -> deepgram.SpeechStreamv2:
        stream = super().stream(language=language, conn_options=conn_options)
        # A private method of the pinned plugin version. A test checks that it is there
        handle = stream._process_stream_event

        def handle_and_report(data: dict[str, Any]) -> None:
            handle(data)
            self._report(data)

        stream._process_stream_event = handle_and_report  # type: ignore[method-assign]
        return stream

    def _report(self, data: dict[str, Any]) -> None:
        event = TURN_EVENTS.get(str(data.get("event")))
        if data.get("type") != "TurnInfo" or event is None:
            return
        words = data.get("words") or []
        last_word_end = words[-1].get("end") if words else None
        window_end = data.get("audio_window_end")
        quiet_s = (
            round(window_end - last_word_end, 2)
            if last_word_end is not None and window_end is not None
            else None
        )
        self._timeline.mark(
            "stt",
            event=event,
            confidence=data.get("end_of_turn_confidence"),
            quiet_s=quiet_s,
            words=len(words),
        )
        if event == "end_of_turn":
            self.last_pauses = find_pauses(words)
            self.last_words_s = measure_words(words)
        if self._listener is None:
            return
        if event == "start_of_turn":
            self._listener.on_turn_started()
        elif event == "eager_end":
            if text := str(data.get("transcript") or "").strip():
                self._listener.on_early_end(text)
        elif event == "resumed":
            self._listener.on_turn_resumed()
        else:
            self._listener.on_turn_ended()
