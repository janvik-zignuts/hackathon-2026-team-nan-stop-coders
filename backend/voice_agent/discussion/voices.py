"""One Deepgram voice for each AI participant, all in one audio track."""

import asyncio
import logging
import time
from collections.abc import AsyncIterable, AsyncIterator
from typing import Protocol

from livekit.agents.metrics import TTSMetrics

from livekit import rtc
from voice_agent.agents import VOICE_IDLE_LIMIT_S, FluxTTS
from voice_agent.contract import DiscussionRound
from voice_agent.timeline import Timeline

logger = logging.getLogger(__name__)


class Voices(Protocol):
    def warm_up(self) -> None: ...

    def speak(
        self, speaker_id: str, sentences: AsyncIterable[str]
    ) -> AsyncIterator[rtc.AudioFrame]: ...

    async def aclose(self) -> None: ...


class FluxVoices:
    """Speech is made here and not by LiveKit's agent, so nobody has to be swapped."""

    def __init__(
        self,
        round_: DiscussionRound,
        *,
        api_key: str,
        warm_limit: int,
        timeline: Timeline,
    ) -> None:
        self._timeline = timeline
        everyone = {one.participant_id: one.voice for one in round_.participants}
        if round_.moderator is not None:
            everyone = {
                round_.moderator.participant_id: round_.moderator.voice,
                **everyone,
            }
        self._voices = {
            speaker_id: FluxTTS(model=voice, api_key=api_key)
            for speaker_id, voice in everyone.items()
        }
        self._used_at: dict[str, float] = {}
        # Deepgram limits the open connections of a project
        self._warm = list(self._voices)[:warm_limit]
        for speaker_id, voice in self._voices.items():
            self._measure(speaker_id, voice)

    def _measure(self, speaker_id: str, voice: FluxTTS) -> None:
        def on_metrics(metrics: TTSMetrics) -> None:
            started_at = metrics.timestamp - metrics.duration
            self._timeline.mark(
                "gd_tts",
                speaker=speaker_id,
                started_at=started_at,
                first_audio_at=started_at + metrics.ttfb if metrics.ttfb >= 0 else None,
                new_connection=not metrics.connection_reused,
                characters=metrics.characters_count,
                cancelled=metrics.cancelled,
            )

        voice.on("metrics_collected", on_metrics)

    def warm_up(self) -> None:
        """Call it every few seconds. Deepgram drops a connection after a minute."""
        now = time.monotonic()
        for speaker_id in self._warm:
            voice = self._voices[speaker_id]
            voice.close_unused()
            used_at = self._used_at.get(speaker_id)
            if used_at is not None:
                if now - used_at < VOICE_IDLE_LIMIT_S:
                    continue
                # Setting an option again drops the connections the plugin kept
                voice.update_options(model=voice.model)
                voice.close_unused()
            voice.prewarm()
            self._used_at[speaker_id] = now

    async def speak(
        self, speaker_id: str, sentences: AsyncIterable[str]
    ) -> AsyncIterator[rtc.AudioFrame]:
        voice = self._voices[speaker_id]
        stream = voice.stream()

        async def feed() -> None:
            async for sentence in sentences:
                stream.push_text(sentence)
            stream.end_input()

        feeding = asyncio.create_task(feed())
        try:
            async for audio in stream:
                yield audio.frame
        finally:
            feeding.cancel()
            await asyncio.gather(feeding, return_exceptions=True)
            await stream.aclose()
            self._used_at[speaker_id] = time.monotonic()
            if speaker_id in self._warm:
                # A stream that was stopped closes its connection
                voice.prewarm()

    async def aclose(self) -> None:
        await asyncio.gather(
            *(voice.aclose() for voice in self._voices.values()),
            return_exceptions=True,
        )
