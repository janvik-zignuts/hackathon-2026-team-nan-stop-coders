"""Deepgram Flux, with the turn events that LiveKit does not pass on."""

from typing import Any, Protocol

from livekit.agents import (
    DEFAULT_API_CONNECT_OPTIONS,
    NOT_GIVEN,
    APIConnectOptions,
    NotGivenOr,
)
from livekit.plugins import deepgram

from voice_agent.timeline import Timeline

TURN_EVENTS = {
    "StartOfTurn": "start_of_turn",
    "EagerEndOfTurn": "eager_end",
    "TurnResumed": "resumed",
    "EndOfTurn": "end_of_turn",
}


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
