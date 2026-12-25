"""Finds good end-of-turn settings for people who pause to think.

    python -m voice_agent.tune_turns

It speaks answers with a Deepgram voice, puts a silence of 1 to 6 seconds in the
middle, and plays them to Flux in real time with each combination of settings. It uses
Deepgram and costs money: about 60 streams of 15 to 20 seconds.
"""

import asyncio
import itertools
import statistics
import time
from collections.abc import Sequence
from dataclasses import dataclass, field

import aiohttp
from livekit.agents import NOT_GIVEN
from livekit.plugins import deepgram

from livekit import rtc
from voice_agent.config import AgentSettings, get_agent_settings
from voice_agent.speech_to_text import FluxSTT
from voice_agent.timeline import Timeline

SAMPLE_RATE = 16000
FRAME_MS = 20
PARALLEL = 10
PAUSES_S = (1.0, 2.0, 3.0, 4.0, 6.0)
THRESHOLDS = (0.7, 0.8)
TIMEOUTS_MS = (3000, 5000, 7000)
# Before and after the pause. The first one stops in the middle of a sentence, the
# second one after a sentence that sounds finished, which is harder
ANSWERS = (
    ("I used Redux there because, um,", "the filters were shared by many pages."),
    ("We made the images smaller first.", "Then we split the bundle by route."),
)


@dataclass
class Listener:
    """Notes when Flux reported something."""

    early_ends: list[float] = field(default_factory=list)
    ends: list[float] = field(default_factory=list)

    def on_turn_started(self) -> None: ...

    def on_early_end(self, text: str) -> None:
        self.early_ends.append(time.monotonic())

    def on_turn_resumed(self) -> None: ...

    def on_turn_ended(self) -> None:
        self.ends.append(time.monotonic())


@dataclass(frozen=True)
class Result:
    threshold: float
    timeout_ms: int
    pause_s: float
    was_cut_off: bool
    # From the last word to the end of the turn. None when no end came
    delay_ms: int | None
    early_ms: int | None
    early_signals: int


async def speak(voice: deepgram.TTSv2, text: str) -> bytes:
    frame = await voice.synthesize(text).collect()
    return _without_silence(bytes(frame.data))


def _without_silence(audio: bytes) -> bytes:
    """The voice adds silence around the words, which would lengthen the pause."""
    samples = memoryview(audio).cast("h")
    loud = [i for i in range(0, len(samples), 80) if abs(samples[i]) > 300]
    if not loud:
        return audio
    return bytes(samples[loud[0] : loud[-1] + 80])


async def play(
    settings: AgentSettings,
    http: aiohttp.ClientSession,
    parts: tuple[bytes, bytes],
    pause_s: float,
    threshold: float,
    timeout_ms: int,
) -> Result:
    listener = Listener()
    flux = FluxSTT(
        timeline=Timeline(),
        listener=listener,
        model=settings.FLUX_STT_MODEL,
        api_key=settings.DEEPGRAM_API_KEY.get_secret_value(),
        eot_threshold=threshold,
        eot_timeout_ms=timeout_ms,
        eager_eot_threshold=settings.FLUX_EAGER_EOT_THRESHOLD or NOT_GIVEN,
        http_session=http,
    )
    stream = flux.stream()

    async def drain() -> None:
        async for _ in stream:
            pass

    reader = asyncio.create_task(drain())
    first, second = parts
    after = b"\0\0" * int(SAMPLE_RATE * (timeout_ms / 1000 + 2))
    audio = first + b"\0\0" * int(SAMPLE_RATE * pause_s) + second + after
    size = SAMPLE_RATE * FRAME_MS // 1000 * 2
    resumes_after_s = len(first) / 2 / SAMPLE_RATE + pause_s
    ends_after_s = resumes_after_s + len(second) / 2 / SAMPLE_RATE

    started = time.monotonic()
    try:
        for number, position in enumerate(range(0, len(audio) - size + 1, size)):
            chunk = audio[position : position + size]
            stream.push_frame(rtc.AudioFrame(chunk, SAMPLE_RATE, 1, size // 2))
            due = started + (number + 1) * FRAME_MS / 1000
            await asyncio.sleep(max(0.0, due - time.monotonic()))
    finally:
        reader.cancel()
        await asyncio.gather(reader, return_exceptions=True)
        await stream.aclose()
    # A little tolerance, because an end can still arrive while the voice goes on
    resumed_at = started + resumes_after_s + 0.3
    finished_at = started + ends_after_s
    return Result(
        threshold,
        timeout_ms,
        pause_s,
        any(at < resumed_at for at in listener.ends),
        _first_after(listener.ends, finished_at),
        _first_after(listener.early_ends, finished_at),
        len(listener.early_ends),
    )


def _first_after(moments: Sequence[float], start: float) -> int | None:
    return next((round((at - start) * 1000) for at in moments if at >= start), None)


def describe(results: Sequence[Result]) -> str:
    pauses = "".join(f"{pause:>7g}s" for pause in PAUSES_S)
    lines = [
        "Cut off, by length of the pause",
        f"threshold  max wait{pauses}   end after  early after  early signals",
    ]
    for threshold, timeout_ms in itertools.product(THRESHOLDS, TIMEOUTS_MS):
        chosen = [
            r
            for r in results
            if (r.threshold, r.timeout_ms) == (threshold, timeout_ms)
        ]
        cells = ""
        for pause in PAUSES_S:
            runs = [r.was_cut_off for r in chosen if r.pause_s == pause]
            cells += f"{f'{sum(runs)}/{len(runs)}':>8}"
        signals = sum(r.early_signals for r in chosen) / max(1, len(chosen))
        lines.append(
            f"{threshold:<9}  {timeout_ms:>5} ms{cells}   "
            f"{_median([r.delay_ms for r in chosen]):>9}  "
            f"{_median([r.early_ms for r in chosen]):>11}  {signals:>5.1f} per answer"
        )
    return "\n".join(lines)


def _median(values: Sequence[int | None]) -> str:
    known = [value for value in values if value is not None]
    return f"{statistics.median(known):.0f} ms" if known else "-"


async def main() -> None:
    settings = get_agent_settings()
    async with aiohttp.ClientSession() as http:
        voice = deepgram.TTSv2(
            model=settings.TTS_VOICE_DEFAULT_TECHNICAL,
            api_key=settings.DEEPGRAM_API_KEY.get_secret_value(),
            sample_rate=SAMPLE_RATE,
            http_session=http,
        )
        answers = [
            (await speak(voice, first), await speak(voice, second))
            for first, second in ANSWERS
        ]
        await voice.aclose()
        gate = asyncio.Semaphore(PARALLEL)

        async def run(
            parts: tuple[bytes, bytes], pause: float, threshold: float, timeout_ms: int
        ) -> Result:
            async with gate:
                return await play(settings, http, parts, pause, threshold, timeout_ms)

        combinations = itertools.product(answers, PAUSES_S, THRESHOLDS, TIMEOUTS_MS)
        results = await asyncio.gather(*(run(*values) for values in combinations))
    print(describe(results))


if __name__ == "__main__":
    asyncio.run(main())
