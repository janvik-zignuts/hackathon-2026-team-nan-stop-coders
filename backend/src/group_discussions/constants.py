from dataclasses import dataclass
from enum import StrEnum

from voice_agent.contract import (
    Knowledge,
    ParticipantTone,
    Personality,
    Stance,
    Tendency,
    Verbosity,
)

MIN_MINUTES = 5
MAX_MINUTES = 20
DEFAULT_MINUTES = 10
# The interview after the discussion needs at least this long
MIN_INTERVIEW_MINUTES = 5
MIN_PARTICIPANTS = 2
MAX_PARTICIPANTS = 5
DEFAULT_PARTICIPANTS = 3
MAX_TOPIC_LENGTH = 200
MAX_BRIEF_LENGTH = 1500
ROUND_NAME = "Group discussion"


class TopicSource(StrEnum):
    FIXED = "fixed"
    BANK = "bank"
    # HR chooses it for each candidate, with the invitation
    CHOOSE_AT_PLAN = "choose_at_plan"


class Gender(StrEnum):
    FEMALE = "female"
    MALE = "male"


class Accent(StrEnum):
    INDIAN = "indian"
    INTERNATIONAL = "international"


@dataclass(frozen=True)
class DiscussionVoice:
    """A Deepgram Flux voice. The interviewers' voices are not in the list."""

    code: str
    gender: Gender
    accent: Accent

    @property
    def model(self) -> str:
        return f"flux-{self.code}-en"


VOICES = {
    voice.code: voice
    for voice in (
        *(
            DiscussionVoice(code, Gender.FEMALE, Accent.INDIAN)
            for code in ("nandini", "riya", "smriti", "meena", "saima", "madhura")
        ),
        *(
            DiscussionVoice(code, Gender.MALE, Accent.INDIAN)
            for code in ("naveen", "rajesh", "sandip", "deepak")
        ),
        *(
            DiscussionVoice(code, Gender.FEMALE, Accent.INTERNATIONAL)
            for code in ("sienna", "jess", "heather", "hannah")
        ),
        *(
            DiscussionVoice(code, Gender.MALE, Accent.INTERNATIONAL)
            for code in ("jordan", "warren", "cole", "cliff", "sean")
        ),
    )
}

# Used when a name is empty, or is also the name of the candidate or an interviewer
NAMES = {
    Gender.FEMALE: ("Nandini", "Riya", "Meera", "Tara", "Isha", "Leela", "Diya"),
    Gender.MALE: ("Ishaan", "Arjun", "Kabir", "Vikram", "Dev", "Aditya", "Nikhil"),
}


@dataclass(frozen=True)
class DefaultParticipant:
    name: str
    voice: str
    tone: ParticipantTone
    stance: Stance
    personality: Personality
    verbosity: Verbosity
    interrupt_tendency: Tendency
    knowledge: Knowledge


MODERATOR_NAME = "Ishaan"
MODERATOR_VOICE = "naveen"

# In this order, so that every group has both sides and different people
DEFAULT_PEOPLE = (
    DefaultParticipant(
        "Nandini",
        "nandini",
        ParticipantTone.FRIENDLY,
        Stance.FOR,
        Personality.ASSERTIVE,
        Verbosity.MEDIUM,
        Tendency.HIGH,
        Knowledge.INFORMED,
    ),
    DefaultParticipant(
        "Arjun",
        "rajesh",
        ParticipantTone.FORMAL,
        Stance.AGAINST,
        Personality.ANALYTICAL,
        Verbosity.MEDIUM,
        Tendency.MEDIUM,
        Knowledge.EXPERT,
    ),
    DefaultParticipant(
        "Riya",
        "riya",
        ParticipantTone.NEUTRAL,
        Stance.DEVILS_ADVOCATE,
        Personality.BALANCED,
        Verbosity.SHORT,
        Tendency.MEDIUM,
        Knowledge.INFORMED,
    ),
    DefaultParticipant(
        "Kabir",
        "sandip",
        ParticipantTone.PASSIONATE,
        Stance.NEUTRAL,
        Personality.EMOTIONAL,
        Verbosity.MEDIUM,
        Tendency.LOW,
        Knowledge.BASIC,
    ),
    DefaultParticipant(
        "Meera",
        "smriti",
        ParticipantTone.NEUTRAL,
        Stance.FOR,
        Personality.RESERVED,
        Verbosity.SHORT,
        Tendency.LOW,
        Knowledge.INFORMED,
    ),
)


class DiscussionMessage:
    VOICES_LISTED = "Discussion voices fetched successfully."
