"""One turn of an AI participant: the model writes it, and their voice speaks it.

Both run as early as possible, so a turn can be ready before it is needed.
"""

import asyncio
import json
import logging
import re
import time
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from typing import Any, Protocol

from openai import AsyncOpenAI
from openai.types.chat import ChatCompletionMessageParam

from livekit import rtc
from voice_agent import prompts
from voice_agent.contract import DiscussionRound
from voice_agent.discussion.floor import Purpose, Speak
from voice_agent.discussion.memory import CANDIDATE, DiscussionMemory
from voice_agent.discussion.voices import Voices
from voice_agent.guardrails import SAFE_FALLBACK, Blocked, filter_speech
from voice_agent.timeline import Timeline

logger = logging.getLogger(__name__)

MAX_OUTPUT_TOKENS = 200
# A pause this long inside the text means that the rest is not coming
GAP_S = 1.5
MAX_TURN_CHARACTERS = 1500


@dataclass(frozen=True)
class Heard:
    """A turn that is not in the memory yet, because it is still being spoken."""

    speaker_id: str
    text: str
    is_cut_off: bool = False


class TextModel(Protocol):
    """Streams the words of one turn."""

    def stream(
        self, messages: list[ChatCompletionMessageParam], cache_key: str
    ) -> AsyncIterator[str]: ...


class OpenAITextModel:
    def __init__(self, client: AsyncOpenAI, *, model: str, timeline: Timeline) -> None:
        # A retry would come too late in a conversation
        self._client = client.with_options(max_retries=0)
        self._model = model
        self._timeline = timeline

    async def stream(
        self, messages: list[ChatCompletionMessageParam], cache_key: str
    ) -> AsyncIterator[str]:
        stream = await self._client.chat.completions.create(
            model=self._model,
            messages=messages,
            reasoning_effort="none",
            max_completion_tokens=MAX_OUTPUT_TOKENS,
            prompt_cache_key=cache_key,
            stream=True,
            stream_options={"include_usage": True},
        )
        async for chunk in stream:
            if chunk.usage is not None:
                details = chunk.usage.prompt_tokens_details
                self._timeline.mark(
                    "llm_usage",
                    purpose="discussion",
                    input_tokens=chunk.usage.prompt_tokens,
                    cached_tokens=details.cached_tokens if details else None,
                    output_tokens=chunk.usage.completion_tokens,
                )
            if chunk.choices and (text := chunk.choices[0].delta.content):
                yield text


class Replay[T]:
    """A stream that several readers can follow, each from the start."""

    def __init__(self) -> None:
        self.items: list[T] = []
        self.is_closed = False
        self._news = asyncio.Event()

    def add(self, item: T) -> None:
        self.items.append(item)
        self._wake()

    def close(self) -> None:
        self.is_closed = True
        self._wake()

    def _wake(self) -> None:
        news, self._news = self._news, asyncio.Event()
        news.set()

    async def read(self) -> AsyncIterator[T]:
        position = 0
        while True:
            while position < len(self.items):
                yield self.items[position]
                position += 1
            if self.is_closed:
                return
            await self._news.wait()

    async def wait_for_item(self) -> bool:
        """Whether there is one. False when the stream ended without any."""
        while not self.items and not self.is_closed:
            await self._news.wait()
        return bool(self.items)


class Utterance:
    """The words and the sound of one turn, while both are still being made."""

    def __init__(self, move: Speak, *, for_text: str | None = None) -> None:
        self.move = move
        # What the candidate had said when it was prepared
        self.for_text = for_text
        self.started_at = time.time()
        self.words: Replay[str] = Replay()
        self.audio: Replay[rtc.AudioFrame] | None = None
        # The model wrote nothing usable
        self.is_fallback = False
        self.voice_error: Exception | None = None
        self.tasks: list[asyncio.Task[None]] = []

    async def full_text(self) -> str:
        async for _ in self.words.read():
            pass
        return self.text

    @property
    def text(self) -> str:
        return "".join(self.words.items).strip()

    @property
    def is_ready(self) -> bool:
        source = self.words if self.audio is None else self.audio
        return bool(source.items)

    def cancel(self) -> None:
        for task in self.tasks:
            task.cancel()
        self.words.close()
        if self.audio is not None:
            self.audio.close()


class Writer:
    def __init__(
        self,
        round_: DiscussionRound,
        memory: DiscussionMemory,
        model: TextModel,
        *,
        timeout_s: float,
        voices: Voices | None = None,
        fallback: Callable[[Speak], str],
        time_left_s: Callable[[], float],
        on_blocked: Callable[[Blocked], None] = lambda _reason: None,
        on_failure: Callable[[Exception], None] = lambda _exc: None,
        timeline: Timeline | None = None,
    ) -> None:
        self._round = round_
        self._memory = memory
        self._model = model
        self._timeout_s = timeout_s
        self._voices = voices
        self._fallback = fallback
        self._time_left_s = time_left_s
        self._on_blocked = on_blocked
        self._on_failure = on_failure
        self._timeline = timeline or Timeline()
        self._people = {one.participant_id: one for one in round_.participants}
        self._allowed = f"{round_.topic} {round_.brief}"
        self._personas = {one: self._describe(one) for one in memory.names}

    def start(
        self,
        move: Speak,
        *,
        heard: Heard | None = None,
        checks_repeats: bool = False,
        for_text: str | None = None,
    ) -> Utterance:
        """Begin to write and to speak. Nothing is heard before it is played.

        With `checks_repeats`, the words are read as a whole first, and written once more
        when they repeat what was said. There is only time for that before the turn.
        """
        utterance = Utterance(move, for_text=for_text)
        if move.is_fixed:
            utterance.words.add(move.text)
            utterance.words.close()
        else:
            utterance.tasks.append(
                asyncio.create_task(self._write(utterance, heard, checks_repeats))
            )
        self._start_voice(utterance)
        return utterance

    def say_again(self, move: Speak, text: str) -> Utterance:
        """The rest of a turn that a cough or a "hmm" has stopped."""
        utterance = Utterance(move)
        utterance.words.add(text)
        utterance.words.close()
        self._start_voice(utterance)
        return utterance

    def _start_voice(self, utterance: Utterance) -> None:
        if self._voices is not None:
            utterance.audio = Replay()
            utterance.tasks.append(asyncio.create_task(self._speak(utterance)))

    async def _speak(self, utterance: Utterance) -> None:
        assert self._voices is not None
        assert utterance.audio is not None
        try:
            for is_last_try in (False, True):
                try:
                    async for frame in self._voices.speak(
                        utterance.move.speaker_id, utterance.words.read()
                    ):
                        utterance.audio.add(frame)
                    return
                except Exception as exc:
                    # Such as a connection that Deepgram had dropped. Once there is
                    # sound, saying it again would repeat the words
                    if is_last_try or utterance.audio.items:
                        utterance.voice_error = exc
                        return
                    logger.warning("Voice failed", extra={"error": type(exc).__name__})
        finally:
            utterance.audio.close()

    # The words

    async def _write(
        self, utterance: Utterance, heard: Heard | None, checks_repeats: bool
    ) -> None:
        move = utterance.move
        try:
            messages = self.messages(move, heard)
            if checks_repeats:
                parts = [part async for part in self._sentences(move, messages)]
                text = "".join(parts)
                if text and self._memory.repeats(move.speaker_id, text):
                    self._timeline.mark("gd_rewrite")
                    messages = self.messages(move, heard, avoid=text)
                    again = [part async for part in self._sentences(move, messages)]
                    parts = again or parts
                for part in parts:
                    utterance.words.add(part)
            else:
                async for part in self._sentences(move, messages):
                    utterance.words.add(part)
            if not utterance.words.items:
                utterance.is_fallback = True
                self._timeline.mark("gd_fallback", purpose=move.purpose.value)
                utterance.words.add(self._fallback(move))
        finally:
            utterance.words.close()

    async def _sentences(
        self, move: Speak, messages: list[ChatCompletionMessageParam]
    ) -> AsyncIterator[str]:
        """Safe sentences. It ends early instead of raising."""
        source = filter_speech(
            self._model.stream(messages, f"verviq-gd-{move.speaker_id}"[:64]),
            allowed=self._allowed,
            on_blocked=lambda reason, _sentence: self._on_blocked(reason),
        )
        name = re.escape(self._memory.names[move.speaker_id])
        is_first = True
        try:
            while True:
                limit = self._timeout_s if is_first else GAP_S
                sentence = await asyncio.wait_for(anext(source), limit)
                if sentence == SAFE_FALLBACK:
                    # It was made for an interview
                    return
                if is_first:
                    # Some answers begin like a script
                    sentence = re.sub(rf"^\W*{name}\s*:\s*", "", sentence)
                    is_first = False
                yield sentence.replace('"', "")
        except StopAsyncIteration:
            return
        except Exception as exc:
            # The message can contain what was said, so only the type is logged
            logger.warning("Turn not written", extra={"error": type(exc).__name__})
            self._on_failure(exc)

    # What the model is told

    def messages(
        self, move: Speak, heard: Heard | None = None, *, avoid: str = ""
    ) -> list[ChatCompletionMessageParam]:
        # What never changes comes first, because OpenAI caches the start of a prompt
        moment = self._moment(move, heard)
        if avoid:
            moment["do_not_say_again"] = avoid
        return [
            {"role": "system", "content": prompts.GD_SYSTEM},
            {"role": "system", "content": self._personas[move.speaker_id]},
            {"role": "user", "content": json.dumps(moment, ensure_ascii=False)},
        ]

    def _describe(self, speaker_id: str) -> str:
        if speaker_id == CANDIDATE:
            return ""
        topic = f"The topic: {self._round.topic}\nBackground: {self._round.brief}"
        name = self._memory.names[speaker_id]
        one = self._people.get(speaker_id)
        if one is None:
            moderator = self._round.moderator
            assert moderator is not None
            tone = prompts.GD_TONES[moderator.tone]
            return f"{prompts.GD_MODERATOR.format(name=name, tone=tone)}\n\n{topic}"
        persona = prompts.GD_PARTICIPANT.format(
            name=name,
            personality=prompts.GD_PERSONALITIES[one.personality],
            tone=prompts.GD_TONES[one.tone],
            knowledge=prompts.GD_KNOWLEDGE[one.knowledge],
        )
        parts = [persona, topic]
        if one.instructions.strip():
            parts.append(
                "Extra guidance from the hiring team. The rules above always win:\n"
                + one.instructions.strip()
            )
        return "\n\n".join(parts)

    def _moment(self, move: Speak, heard: Heard | None) -> dict[str, Any]:
        memory = self._memory
        names = memory.names
        me = move.speaker_id
        turns = [
            [names[turn.speaker_id], _shown(turn.text, turn.interrupted_by is not None)]
            for turn in memory.recent()
        ]
        if heard is not None:
            turns.append(
                [names[heard.speaker_id], _shown(heard.text, heard.is_cut_off)]
            )
        target = names.get(move.target_id or "", "the others")
        moment: dict[str, Any] = {
            "candidate": names[CANDIDATE],
            "ai_participants": [
                name for one, name in names.items() if one != CANDIDATE
            ],
            "summary_so_far": memory.summary,
            "points_so_far": [
                {
                    "point": point.label,
                    "by": names[point.speaker_id],
                    "side": point.side,
                    "answered_by": [names[one] for one in point.rebutted_by],
                }
                for point in memory.points
            ],
            "minutes_left": max(0, round(self._time_left_s() / 60)),
            "recent_turns": turns,
        }
        if me in self._people:
            moment["your_side"] = prompts.GD_SIDES[memory.side_of(me)]
            moment["your_private_notes"] = memory.notes.get(me, [])
            if move.purpose in (Purpose.ARGUE, Purpose.REBUT):
                unfinished = memory.unfinished.get(me)
                if unfinished:
                    moment["you_were_cut_off_before_saying"] = unfinished
        low, high = move.words
        moment["words"] = f"{low} to {high}"
        moment["task"] = prompts.GD_TASKS[move.purpose.value].format(
            target=target, candidate=names[CANDIDATE]
        )
        return moment


def _shown(text: str, is_cut_off: bool) -> str:
    text = text[-MAX_TURN_CHARACTERS:]
    return f"{text} [cut off]" if is_cut_off else text
