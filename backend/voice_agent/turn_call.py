"""The one model call for each reply of the candidate: guardrails, flow and wording.

The model writes the decision first and what to say last, in one stream. The
orchestrator can approve the decision before the first word is spoken.
"""

import asyncio
import json
import logging
import time
from collections.abc import AsyncIterator, Coroutine, Sequence
from dataclasses import dataclass
from typing import Any

from jiter import from_json
from openai import AsyncOpenAI
from openai.types.chat import ChatCompletionMessageParam
from openai.types.shared_params import ResponseFormatJSONSchema

from voice_agent import prompts
from voice_agent.contract import (
    Action,
    Category,
    Decision,
    PlanAgent,
    TurnReply,
    Verdict,
    WrittenQuestion,
)
from voice_agent.guardrails import find_blocked, pre_check
from voice_agent.language import is_surely_not_english
from voice_agent.timeline import Timeline

logger = logging.getLogger(__name__)

MAX_REPLY_CHARACTERS = 6000
MAX_OUTPUT_TOKENS = 300
# The end of a call that nobody waits for any more
CALL_LIMIT_S = 15.0
# A pause this long inside the speech means that the rest is not coming
SPEECH_GAP_S = 1.5
ACKNOWLEDGEMENT_LIMIT_S = 0.7
# A little more than the prompt asks for, because models do not count exactly
ACKNOWLEDGEMENT_MAX_WORDS = 11
# Refresh the connection when nothing was sent for this long
IDLE_LIMIT_S = 50.0

RESPONSE_FORMAT: ResponseFormatJSONSchema = {
    "type": "json_schema",
    "json_schema": {
        "name": "turn_reply",
        "strict": True,
        "schema": TurnReply.model_json_schema(),
    },
}

QUESTION_FORMAT: ResponseFormatJSONSchema = {
    "type": "json_schema",
    "json_schema": {
        "name": "written_question",
        "strict": True,
        "schema": WrittenQuestion.model_json_schema(),
    },
}


@dataclass(frozen=True)
class Turn:
    speaker: str
    text: str


@dataclass(frozen=True)
class TurnInput:
    """Never add expected points or answer keys here: they could leak into speech."""

    reply: str
    question: str | None
    skill: str | None
    next_question: str | None
    follow_ups_used: int
    allows_follow_up: bool
    allows_hint: bool
    is_closing: bool
    # What a candidate may hear about the job, the company and the next steps
    approved_info: dict[str, object]
    # A practical question, and what could be read on the shared screen
    is_practical: bool
    is_sharing: bool
    shared_screen: str | None
    agents: Sequence[PlanAgent]
    asking_agent_id: str
    # The persona of the interviewer who is speaking
    instructions: str
    recent_turns: Sequence[Turn]
    # Only these interviewers are in this part of the interview
    follow_up_agent_ids: Sequence[str] = ()

    def messages(self) -> list[ChatCompletionMessageParam]:
        # What never changes comes first, because OpenAI caches the start of a prompt
        return [
            {"role": "system", "content": prompts.TURN_SYSTEM},
            {"role": "system", "content": self.instructions},
            {"role": "user", "content": self._describe()},
        ]

    def _describe(self) -> str:
        actions = [Action.NEXT, Action.POLICY]
        if self.allows_follow_up:
            actions.insert(1, Action.FOLLOW_UP)
        moment: dict[str, object] = {
            "stage": "closing" if self.is_closing else "question",
            "interviewers": [
                {
                    "agent_id": agent.agent_id,
                    "name": agent.display_name,
                    "role": agent.role_type.value,
                }
                for agent in self.agents
            ],
            "asking_agent_id": self.asking_agent_id,
            "follow_up_agent_ids": list(self.follow_up_agent_ids)
            or [self.asking_agent_id],
            "question": self.question,
            "skill": self.skill,
            "follow_ups_used": self.follow_ups_used,
            "allowed_actions": actions,
            "may_hint": self.allows_hint,
            "next_question": self.next_question,
            "recent_turns": [[turn.speaker, turn.text] for turn in self.recent_turns],
            "approved_info": self.approved_info,
            "candidate_reply": self.reply[:MAX_REPLY_CHARACTERS],
        }
        if self.is_practical or self.is_sharing:
            moment["is_practical_question"] = self.is_practical
            moment["is_sharing_screen"] = self.is_sharing
            moment["shared_screen"] = self.shared_screen
        return json.dumps(moment, ensure_ascii=False)


class ReplyParser:
    """Reads the JSON while it is still being written."""

    def __init__(self) -> None:
        self.decision: Decision | None = None
        self._received = ""
        self._said = ""

    @property
    def is_finished(self) -> bool:
        return self._received.rstrip().endswith("}")

    def feed(self, chunk: str) -> str:
        """The new part of `say`. Raises ValueError when the decision is not valid."""
        self._received += chunk
        try:
            reply = from_json(self._received.encode(), partial_mode="trailing-strings")
        except ValueError:
            # Cut in the middle of something. The next chunk completes it
            return ""
        if not isinstance(reply, dict) or "say" not in reply:
            return ""
        if self.decision is None:
            fields = {key: value for key, value in reply.items() if key != "say"}
            self.decision = Decision.model_validate(fields)
        new = str(reply["say"])[len(self._said) :]
        self._said += new
        return new


class TurnCall:
    """One running call. It never raises: a failed call has no decision and no speech.

    A call that is not needed any more is left to finish. Stopping it would close its
    connection, and the next call would wait for a new one.
    """

    def __init__(
        self, data: TurnInput, chunks: AsyncIterator[str], timeline: Timeline
    ) -> None:
        self.data = data
        self.started_at = time.time()
        # The model wrote everything, and all of it arrived
        self.is_complete = False
        self._chunks = chunks
        self._timeline = timeline
        self._decision: asyncio.Future[Decision | None] = (
            asyncio.get_running_loop().create_future()
        )
        self._speech: asyncio.Queue[str | None] = asyncio.Queue()
        self.task = asyncio.create_task(self._read())

    async def _read(self) -> None:
        parser = ReplyParser()
        try:
            async with asyncio.timeout(CALL_LIMIT_S):
                async for chunk in self._chunks:
                    text = parser.feed(chunk)
                    if parser.decision is not None and not self._decision.done():
                        self._decision.set_result(
                            check_decision(parser.decision, self.data)
                        )
                    if text:
                        self._speech.put_nowait(text)
            self.is_complete = parser.is_finished
        except Exception as exc:
            # The message can contain what the candidate said, so only the type is logged
            logger.warning("Turn call failed", extra={"error": type(exc).__name__})
            self._timeline.mark("turn_call_failed", error=type(exc).__name__)
        finally:
            if not self._decision.done():
                self._decision.set_result(None)
            self._speech.put_nowait(None)

    @property
    def is_decided(self) -> bool:
        return self._decision.done()

    async def decision(self, timeout_s: float) -> Decision | None:
        """None when the call failed or is late. `is_decided` tells which."""
        await asyncio.wait({self._decision}, timeout=timeout_s)
        return self._decision.result() if self._decision.done() else None

    async def speech(self) -> AsyncIterator[str]:
        """What to say, as it is written. It can be read once."""
        while True:
            try:
                text = await asyncio.wait_for(self._speech.get(), SPEECH_GAP_S)
            except TimeoutError:
                return
            if text is None:
                return
            yield text

    async def acknowledgement(self) -> str | None:
        """The few words before the next question, or None when they are not usable."""
        text = ""
        try:
            async with asyncio.timeout(ACKNOWLEDGEMENT_LIMIT_S):
                async for part in self.speech():
                    text += part
        except TimeoutError:
            return None
        text = text.strip()
        if (
            not self.is_complete
            or not text
            or "?" in text
            or len(text.split()) > ACKNOWLEDGEMENT_MAX_WORDS
            or find_blocked(text) is not None
        ):
            return None
        return text if text[-1] in ".!" else f"{text}."


class TurnCaller:
    """Makes the calls to OpenAI, and keeps a connection ready for them."""

    def __init__(
        self,
        client: AsyncOpenAI,
        *,
        model: str,
        probe_timeout_ms: int,
        timeline: Timeline | None = None,
    ) -> None:
        # A retry would come too late in a conversation
        self._client = client.with_options(max_retries=0)
        self._model = model
        self._probe_timeout_s = probe_timeout_ms / 1000
        self._timeline = timeline or Timeline()
        self._used_at = 0.0
        self._tasks: set[asyncio.Task[None]] = set()

    def start(self, data: TurnInput) -> TurnCall:
        call = TurnCall(data, self._stream(data), self._timeline)
        self._keep(call.task)
        return call

    async def _stream(self, data: TurnInput) -> AsyncIterator[str]:
        self._used_at = time.monotonic()
        stream = await self._client.chat.completions.create(
            model=self._model,
            messages=data.messages(),
            response_format=RESPONSE_FORMAT,
            reasoning_effort="none",
            max_completion_tokens=MAX_OUTPUT_TOKENS,
            prompt_cache_key="verviq-turn",
            stream=True,
            stream_options={"include_usage": True},
        )
        async for chunk in stream:
            if chunk.usage is not None:
                details = chunk.usage.prompt_tokens_details
                self._timeline.mark(
                    "llm_usage",
                    purpose="turn",
                    input_tokens=chunk.usage.prompt_tokens,
                    cached_tokens=details.cached_tokens if details else None,
                    output_tokens=chunk.usage.completion_tokens,
                )
            if chunk.choices and (text := chunk.choices[0].delta.content):
                yield text

    def warm_up(self, data: TurnInput) -> None:
        """Prepare the connections, the schema and the prompt cache for the first turn."""
        self._keep(asyncio.create_task(self._quietly(self._tiny_call(data))))
        # At the same time, so that it opens a second connection: an early call that is
        # not used can still be busy when the real one starts
        self._keep(asyncio.create_task(self._quietly(self._touch())))

    def keep_connected(self) -> None:
        """Called when the candidate begins to speak, so a call will follow."""
        if time.monotonic() - self._used_at > IDLE_LIMIT_S:
            self._keep(asyncio.create_task(self._quietly(self._touch())))

    async def _tiny_call(self, data: TurnInput) -> None:
        self._used_at = time.monotonic()
        await self._client.chat.completions.create(
            model=self._model,
            messages=data.messages(),
            response_format=RESPONSE_FORMAT,
            reasoning_effort="none",
            max_completion_tokens=16,
            prompt_cache_key="verviq-turn",
        )

    async def _touch(self) -> None:
        """The cheapest request there is. It uses no tokens."""
        self._used_at = time.monotonic()
        await self._client.models.retrieve(self._model)

    async def _quietly(self, request: Coroutine[Any, Any, None]) -> None:
        try:
            async with asyncio.timeout(CALL_LIMIT_S):
                await request
        except Exception as exc:
            logger.warning("Warm-up failed", extra={"error": type(exc).__name__})

    async def write_probe(self, topic: str) -> str | None:
        """A question about the topic, or None when it could not be written safely."""
        try:
            async with asyncio.timeout(self._probe_timeout_s):
                completion = await self._client.chat.completions.create(
                    model=self._model,
                    messages=[
                        {"role": "system", "content": prompts.PROBE},
                        {"role": "user", "content": topic},
                    ],
                    reasoning_effort="none",
                    max_completion_tokens=100,
                )
        except Exception as exc:
            logger.warning("Probe call failed", extra={"error": type(exc).__name__})
            return None
        text = (completion.choices[0].message.content or "").strip().strip('"')
        if not text or find_blocked(text):
            logger.warning("Probe was empty or blocked")
            return None
        return text

    async def write_question(self, brief: str) -> WrittenQuestion | None:
        """The next main question, or None when it could not be written safely."""
        try:
            async with asyncio.timeout(self._probe_timeout_s):
                completion = await self._client.chat.completions.create(
                    model=self._model,
                    messages=[
                        {"role": "system", "content": prompts.QUESTION},
                        {"role": "user", "content": brief},
                    ],
                    response_format=QUESTION_FORMAT,
                    reasoning_effort="none",
                    max_completion_tokens=150,
                    prompt_cache_key="verviq-question",
                )
            written = WrittenQuestion.model_validate_json(
                completion.choices[0].message.content or ""
            )
        except Exception as exc:
            logger.warning("Question call failed", extra={"error": type(exc).__name__})
            return None
        if not written.question.strip() or find_blocked(written.question):
            logger.warning("Question was empty or blocked")
            return None
        return written

    async def aclose(self) -> None:
        tasks = list(self._tasks)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    def _keep(self, task: asyncio.Task[None]) -> None:
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)


def simple_decision(
    category: Category = Category.ANSWER, addressed_agent_id: str | None = None
) -> Decision:
    """A decision that was made without the model."""
    is_answer = category is Category.ANSWER
    return Decision(
        category=category,
        addressed_agent_id=addressed_agent_id,
        verdict=Verdict.NONE,
        action=Action.NEXT if is_answer else Action.POLICY,
        skill=None,
        speaker_agent_id=None,
        follow_up_kind="follow_up",
        follow_up_text=None,
    )


def fallback_decision(reply: str, agents: Sequence[PlanAgent]) -> Decision:
    """The local check when it matches, otherwise a normal answer."""
    match = pre_check(reply, agents)
    if match is None and is_surely_not_english(reply):
        return simple_decision(Category.OTHER_LANGUAGE)
    if match is None:
        return simple_decision()
    return simple_decision(match.category, match.addressed_agent_id)


def check_decision(decision: Decision, data: TurnInput) -> Decision:
    """Correct what the model may get wrong, so the orchestrator can rely on it.

    A follow-up without a usable question stays a follow-up: the orchestrator may then
    ask the one that a person approved.
    """
    changes: dict[str, object] = {}
    known = {agent.agent_id for agent in data.agents}
    if decision.addressed_agent_id not in known:
        changes["addressed_agent_id"] = None
    if decision.speaker_agent_id not in known:
        changes["speaker_agent_id"] = None
    text = (decision.follow_up_text or "").strip()
    is_usable = bool(text) and find_blocked(text, allowed=data.question or "") is None
    changes["follow_up_text"] = text if is_usable else None
    if decision.category is not Category.ANSWER:
        changes |= {"action": Action.POLICY, "follow_up_text": None}
    elif decision.action in (Action.POLICY, Action.PROBE):
        # Only the orchestrator decides when there is time for a probe
        changes["action"] = Action.NEXT
    return decision.model_copy(update=changes)
