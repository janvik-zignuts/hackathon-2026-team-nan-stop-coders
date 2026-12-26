"""Builds one LiveKit agent for each interviewer in the plan."""

import asyncio
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from livekit.agents import Agent, StopResponse, llm
from livekit.agents.metrics import TTSMetrics
from livekit.plugins import deepgram

from voice_agent import prompts
from voice_agent.config import AgentSettings
from voice_agent.contract import Channel, LivePlan, PlanAgent
from voice_agent.timeline import Timeline

# Deepgram closes a voice connection after 60 seconds without a message, but the
# plugin would still try to use it
VOICE_IDLE_LIMIT_S = 45


@dataclass(frozen=True)
class Pauses:
    """Between the words of one turn. Only shown to people, never scored."""

    longest_ms: int
    # Of 2 seconds or more
    long: int


@dataclass(frozen=True)
class CandidateTurn:
    text: str
    started_at: float
    ended_at: float
    channel: Channel = Channel.VOICE
    # The question a typed message was written for
    question_id: str | None = None
    # ID of a typed message, which has its own record
    record_id: str | None = None
    pauses: Pauses | None = None


class FluxTTS(deepgram.TTSv2):
    """Deepgram Flux, but closes a connection as soon as it is no longer needed.

    The plugin closes it only before the next speech. The candidate would wait for that,
    and Deepgram has often dropped the connection by then, which logs an error.
    """

    _closing: asyncio.Task[None] | None = None

    def close_unused(self) -> None:
        """Close the dropped connections in the background. Speech does not wait."""
        if self._closing is not None and not self._closing.done():
            return
        # Private parts of the pinned plugin version
        if self._pool._to_close:
            self._closing = asyncio.create_task(self._pool._drain_to_close())


class InterviewerAgent(Agent):
    """One interviewer. It never replies by itself: the runner decides every reply."""

    def __init__(
        self,
        persona: PlanAgent,
        *,
        instructions: str,
        voice: FluxTTS | None,
        on_turn: Callable[[CandidateTurn], None],
        timeline: Timeline,
    ) -> None:
        super().__init__(instructions=instructions, id=persona.agent_id, tts=voice)
        self.persona = persona
        # What the model is told about this interviewer
        self.persona_text = instructions
        self.entered = asyncio.Event()
        self._voice = voice
        self._voice_used_at: float | None = None
        self._on_turn = on_turn
        self._timeline = timeline
        if voice is not None:
            voice.on("metrics_collected", self._on_voice_metrics)

    def _on_voice_metrics(self, metrics: TTSMetrics) -> None:
        started_at = metrics.timestamp - metrics.duration
        self._timeline.mark(
            "tts",
            agent=self.persona.display_name,
            started_at=started_at,
            # -1 means that no audio came
            first_audio_at=started_at + metrics.ttfb if metrics.ttfb >= 0 else None,
            connect_ms=round(metrics.acquire_time * 1000),
            new_connection=not metrics.connection_reused,
            cancelled=metrics.cancelled,
        )

    async def on_enter(self) -> None:
        self.entered.set()

    async def on_exit(self) -> None:
        self.entered.clear()

    async def on_user_turn_completed(
        self, turn_ctx: llm.ChatContext, new_message: llm.ChatMessage
    ) -> None:
        text = (new_message.text_content or "").strip()
        if text:
            now = time.time()
            self._on_turn(
                CandidateTurn(
                    text,
                    started_at=new_message.metrics.get("started_speaking_at", now),
                    ended_at=new_message.metrics.get("stopped_speaking_at", now),
                )
            )
        # The runner replies
        raise StopResponse

    def warm_up_voice(self) -> None:
        """Have an open voice connection ready, so that speech starts sooner."""
        if self._voice is None:
            return
        # Such as the connection of an interrupted speech
        self._voice.close_unused()
        now = time.monotonic()
        if self._voice_used_at is not None:
            if now - self._voice_used_at < VOICE_IDLE_LIMIT_S:
                return
            # Setting an option again drops the connections the plugin kept
            self._voice.update_options(model=self._voice.model)
            self._voice.close_unused()
        self._voice.prewarm()
        self._timeline.mark(
            "voice_warmed",
            agent=self.persona.display_name,
            reconnect=self._voice_used_at is not None,
        )
        self._voice_used_at = now

    def voice_was_used(self) -> None:
        self._voice_used_at = time.monotonic()
        if self._voice is not None:
            # An interrupted speech closes its connection. This opens a new one if needed
            self._voice.prewarm()


def build_agents(
    plan: LivePlan,
    settings: AgentSettings,
    *,
    on_turn: Callable[[CandidateTurn], None],
    with_voice: bool = True,
    timeline: Timeline | None = None,
) -> dict[str, InterviewerAgent]:
    return {
        persona.agent_id: InterviewerAgent(
            persona,
            instructions=build_instructions(plan, persona),
            voice=_build_voice(persona, settings) if with_voice else None,
            on_turn=on_turn,
            timeline=timeline or Timeline(),
        )
        for persona in plan.agents
    }


def _build_voice(persona: PlanAgent, settings: AgentSettings) -> FluxTTS:
    return FluxTTS(
        model=persona.voice or settings.default_voice(persona.role_type),
        api_key=settings.DEEPGRAM_API_KEY.get_secret_value(),
    )


def build_instructions(plan: LivePlan, persona: PlanAgent) -> str:
    """Who the interviewer is. The rules for all of them are in `TURN_SYSTEM`."""
    parts = [
        prompts.ROLES[persona.role_type],
        (
            f"Your name is {persona.display_name}. You are an AI interviewer, and you "
            f"say so when somebody asks. The interview is for the job "
            f"{plan.job.title}. "
            f"The candidate's first name is {plan.candidate.first_name}; use it "
            f"rarely. {prompts.TONES[persona.tone]} "
            f"{prompts.STRICTNESS[persona.strictness]}"
        ),
    ]
    if persona.instructions.strip():
        parts.append(
            "Extra guidance from the hiring team. The rules above always win:\n"
            + persona.instructions.strip()
        )
    return "\n\n".join(parts)


def describe_approved_info(plan: LivePlan) -> dict[str, Any]:
    """All that a candidate may hear. Nothing else is ever given to the model."""
    return {
        "job": plan.job.title,
        "experience": plan.job.experience,
        "responsibilities": plan.job.responsibilities,
        "skills": [
            {
                "name": skill.name,
                "need": skill.need,
                "in_resume": skill.is_claimed,
                "resume_line": skill.resume_quote,
            }
            for skill in plan.job.skills
        ],
        "company": plan.company_blurb or "",
        "next_steps": plan.next_steps,
        "this_interview": (
            f"About {round(plan.settings.total_duration_s / 60)} minutes with AI "
            "interviewers. People of the hiring team read the answers and decide."
        ),
    }
