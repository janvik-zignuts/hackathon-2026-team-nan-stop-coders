"""Reads single pictures of the shared screen, never the whole video.

Off without `SCREEN_READING_MODEL`. Then the interviewers say that they cannot see the
screen, and ask for an explanation or for the code in the chat.
"""

import asyncio
import base64
import logging
import time
from collections.abc import Callable

from livekit.agents.utils.images import EncodeOptions, ResizeOptions, encode
from openai import AsyncOpenAI

from livekit import rtc
from voice_agent import prompts

logger = logging.getLogger(__name__)

# One picture is enough for one answer
MIN_GAP_S = 20.0
READ_LIMIT_S = 12.0
MAX_WIDTH = 1280
MAX_HEIGHT = 1280
MAX_TEXT = 3000


class ScreenReader:
    def __init__(
        self,
        client: AsyncOpenAI,
        *,
        model: str,
        max_reads: int,
        on_read: Callable[[str, str | None], None],
        on_error: Callable[[Exception], None],
    ) -> None:
        self._client = client.with_options(max_retries=0)
        self._model = model
        self._reads_left = max_reads
        self._on_read = on_read
        self._on_error = on_error
        self._frame: rtc.VideoFrame | None = None
        self._stream: rtc.VideoStream | None = None
        self._following: asyncio.Task[None] | None = None
        self._reading: asyncio.Task[None] | None = None
        self._read_at = 0.0

    @property
    def is_available(self) -> bool:
        return bool(self._model)

    def follow(self, track: rtc.Track) -> None:
        """Keep only the newest picture of this track, in memory."""
        if not self.is_available:
            return
        self.stop_following()
        self._stream = rtc.VideoStream(track, capacity=1)
        self._following = asyncio.create_task(self._keep_newest(self._stream))

    async def _keep_newest(self, stream: rtc.VideoStream) -> None:
        try:
            async for event in stream:
                self._frame = event.frame
        finally:
            await stream.aclose()

    def stop_following(self) -> None:
        if self._following is not None:
            self._following.cancel()
        self._following = self._stream = self._frame = None

    def read(self, question_id: str | None, question: str | None) -> None:
        """Start reading in the background, when that is allowed again."""
        now = time.monotonic()
        if (
            not self.is_available
            or self._frame is None
            or self._reads_left <= 0
            or now - self._read_at < MIN_GAP_S
            or (self._reading is not None and not self._reading.done())
        ):
            return
        self._read_at = now
        self._reads_left -= 1
        self._reading = asyncio.create_task(
            self._read(self._frame, question_id, question or "")
        )

    async def _read(
        self, frame: rtc.VideoFrame, question_id: str | None, question: str
    ) -> None:
        try:
            async with asyncio.timeout(READ_LIMIT_S):
                # Encoding is work for the processor, so not on the event loop
                picture = await asyncio.to_thread(_to_jpeg, frame)
                completion = await self._client.chat.completions.create(
                    model=self._model,
                    messages=[
                        {"role": "system", "content": prompts.SCREEN},
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": f"Question: {question}"},
                                {
                                    "type": "image_url",
                                    "image_url": {"url": picture, "detail": "high"},
                                },
                            ],
                        },
                    ],
                    max_completion_tokens=600,
                )
        except Exception as exc:
            logger.warning("Screen not read", extra={"error": type(exc).__name__})
            self._on_error(exc)
            return
        text = (completion.choices[0].message.content or "").strip()[:MAX_TEXT]
        if text and text != prompts.SCREEN_NOTHING:
            self._on_read(text, question_id)

    async def aclose(self) -> None:
        tasks = [task for task in (self._following, self._reading) if task is not None]
        self.stop_following()
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


def _to_jpeg(frame: rtc.VideoFrame) -> str:
    size = ResizeOptions(
        width=MAX_WIDTH, height=MAX_HEIGHT, strategy="scale_aspect_fit"
    )
    data = encode(frame, EncodeOptions(format="JPEG", resize_options=size, quality=70))
    return f"data:image/jpeg;base64,{base64.b64encode(data).decode()}"
