"""Settings of the live interview agent, read from the same .env as the API.

They are separate because the agent runs on its own and never needs the database.
"""

from enum import StrEnum
from functools import lru_cache
from typing import Self

from pydantic import AliasChoices, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from voice_agent.contract import RoleType


class PlanSourceKind(StrEnum):
    HTTP = "http"
    FIXTURE = "fixture"


class RecorderKind(StrEnum):
    HTTP = "http"
    LOCAL = "local"


class AgentSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    LIVEKIT_URL: str = ""
    LIVEKIT_API_KEY: str = ""
    LIVEKIT_API_SECRET: SecretStr = SecretStr("")
    # The API sends rooms to this name. Use another one for each running agent, so that
    # a local agent does not take the calls of the deployed one
    LIVEKIT_AGENT_NAME: str = "verviq-interviewer"
    DEEPGRAM_API_KEY: SecretStr = SecretStr("")
    # The API uses the first name, and older files of the agent the second
    OPEN_AI_KEY: SecretStr = Field(
        default=SecretStr(""),
        validation_alias=AliasChoices("OPEN_AI_API_KEY", "OPEN_AI_KEY"),
    )

    OPENAI_MODEL_LIVE: str = "gpt-5.4-mini"
    # How long to wait for the model after the end of a turn. Then the local check and
    # the planned question are used instead
    TURN_TIMEOUT_MS: int = Field(default=2500, gt=0)
    PROBE_TIMEOUT_MS: int = Field(default=4000, gt=0)

    # A model that can read pictures. Empty means that nobody reads the shared screen
    SCREEN_READING_MODEL: str = ""
    # Each reading is a paid request
    SCREEN_READS_MAX: int = Field(default=10, ge=0, le=50)

    FLUX_STT_MODEL: str = "flux-general-en"
    # Lower ends a turn sooner, but can cut off a pause to think.
    FLUX_EOT_THRESHOLD: float = Field(default=0.7, ge=0.5, le=0.9)
    # The turn ends after this much silence, whatever the threshold says
    FLUX_EOT_TIMEOUT_MS: int = Field(default=4000, ge=500, le=10000)
    # The model starts at this earlier signal. Not higher than the threshold above.
    # 0 turns it off
    FLUX_EAGER_EOT_THRESHOLD: float = Field(default=0.4, ge=0, le=0.9)

    TTS_VOICE_DEFAULT_HR: str = "flux-priya-en"
    TTS_VOICE_DEFAULT_TECHNICAL: str = "flux-rohan-en"
    TTS_VOICE_DEFAULT_MANAGER: str = "flux-florence-en"

    # Shorter sounds than this ("hmm", a cough) do not interrupt the agent
    INTERRUPTION_MIN_DURATION_S: float = Field(default=0.6, ge=0)
    INTERRUPTION_MIN_WORDS: int = Field(default=2, ge=0)
    # Must be shorter than the time LiveKit keeps the room without the candidate, which is
    # `DEPARTURE_TIMEOUT_SECONDS` of the API
    REJOIN_TIMEOUT_S: float = Field(default=180, gt=0)
    # Steady noise without words counts as silence after this long
    NOISE_LIMIT_S: float = Field(default=60, gt=0)

    # After this much sound without a word, the agent says that it cannot hear the
    # candidate clearly, at most once for each question. 0 turns it off
    UNCLEAR_SPEECH_S: float = Field(default=12, ge=0)

    # The group discussion. `console` and local rooms use its sample plan with GD_FIXTURE
    GD_FIXTURE: bool = False
    # Shorter than in an interview: the AI must stop as soon as the candidate speaks
    GD_INTERRUPTION_MIN_DURATION_S: float = Field(default=0.2, ge=0)
    # A sound without words pauses the AI for this long, and then it goes on
    GD_FALSE_INTERRUPTION_S: float = Field(default=0.8, gt=0)
    # How long to wait for the first words of an AI participant
    GD_UTTERANCE_TIMEOUT_MS: int = Field(default=3000, gt=0)
    # Open connections to Deepgram for the next speakers. Each project has a limit
    GD_WARM_VOICES: int = Field(default=6, ge=1, le=6)

    BACKEND_INTERNAL_URL: str = "http://localhost:8000"
    INTERNAL_SERVICE_TOKEN: SecretStr = SecretStr("")
    PLAN_SOURCE: PlanSourceKind = PlanSourceKind.HTTP
    RECORDER: RecorderKind = RecorderKind.HTTP
    # Local records, and records that still have to be sent. Use a disk that survives a
    # restart
    RECORDER_DIR: str = ".interview-records"
    # Also print the timeline, for a server whose files are lost
    TIMELINE_TO_LOG: bool = False

    @model_validator(mode="after")
    def _eager_fits_flux(self) -> Self:
        eager = self.FLUX_EAGER_EOT_THRESHOLD
        if eager and not 0.3 <= eager <= self.FLUX_EOT_THRESHOLD:
            raise ValueError(
                "FLUX_EAGER_EOT_THRESHOLD must be 0, or from 0.3 to FLUX_EOT_THRESHOLD."
            )
        return self

    def unusable_keys(self) -> list[str]:
        """Names of the required settings that are empty or were damaged when copied."""
        values = {
            "LIVEKIT_URL": self.LIVEKIT_URL,
            "LIVEKIT_API_KEY": self.LIVEKIT_API_KEY,
            "LIVEKIT_API_SECRET": self.LIVEKIT_API_SECRET.get_secret_value(),
            "DEEPGRAM_API_KEY": self.DEEPGRAM_API_KEY.get_secret_value(),
            "OPEN_AI_API_KEY": self.OPEN_AI_KEY.get_secret_value(),
        }
        # Text editors turn hyphens into long dashes, which no key contains
        return [
            name for name, value in values.items() if not value or not value.isascii()
        ]

    def default_voice(self, role_type: RoleType) -> str:
        if role_type is RoleType.HR or role_type is RoleType.CULTURE:
            return self.TTS_VOICE_DEFAULT_HR
        if role_type is RoleType.MANAGER:
            return self.TTS_VOICE_DEFAULT_MANAGER
        return self.TTS_VOICE_DEFAULT_TECHNICAL


@lru_cache
def get_agent_settings() -> AgentSettings:
    return AgentSettings()
