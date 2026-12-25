from typing import Annotated, Self

from pydantic import (
    BaseModel,
    BeforeValidator,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from src.gd_evaluations.constants import (
    DEFAULT_ROUND_WEIGHT,
    FULL_SHARE,
    MAX_ROUND_WEIGHT,
    Competency,
)
from src.group_discussions.constants import (
    DEFAULT_MINUTES,
    DEFAULT_PARTICIPANTS,
    MAX_BRIEF_LENGTH,
    MAX_MINUTES,
    MAX_PARTICIPANTS,
    MAX_TOPIC_LENGTH,
    MIN_MINUTES,
    MIN_PARTICIPANTS,
    VOICES,
    Accent,
    Gender,
    TopicSource,
)
from src.schemas import IdStr
from voice_agent.contract import (
    CandidateStance,
    Conclusion,
    DiscussionFormat,
    Knowledge,
    ParticipantTone,
    Personality,
    Stance,
    Tendency,
    TopicCategory,
    Verbosity,
)


def _remove_null_characters(value: object) -> object:
    # PostgreSQL cannot save them, and text pasted from a PDF can hold some
    return value.replace("\x00", "") if isinstance(value, str) else value


def _check_voice(value: str) -> str:
    if value and value not in VOICES:
        raise ValueError("Choose a voice from the list of discussion voices.")
    return value


Clean = BeforeValidator(_remove_null_characters)
TopicTitle = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=MAX_TOPIC_LENGTH), Clean
]
Brief = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=MAX_BRIEF_LENGTH), Clean
]
PersonName = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=60), Clean
]
VoiceCode = Annotated[str, StringConstraints(max_length=40)]


class ModeratorSetup(BaseModel):
    name: PersonName = Field(default="", description="Empty: the standard name")
    voice: VoiceCode = Field(default="", description="Empty: the standard voice")
    tone: ParticipantTone = ParticipantTone.NEUTRAL

    _known_voice = field_validator("voice")(_check_voice)


class ParticipantSetup(BaseModel):
    """One AI participant. Everything that is left out gets a balanced standard."""

    name: PersonName = ""
    voice: VoiceCode = ""
    tone: ParticipantTone | None = None
    stance: Stance | None = Field(
        default=None, description="Never shown to the candidate"
    )
    personality: Personality | None = None
    verbosity: Verbosity | None = Field(
        default=None, description="15-25, 25-45 or 45-70 words in one turn"
    )
    interrupt_tendency: Tendency | None = None
    knowledge: Knowledge | None = None
    instructions: Annotated[
        str, StringConstraints(strip_whitespace=True, max_length=500), Clean
    ] = Field(default="", description="Extra guidance. The safety rules always win")

    _known_voice = field_validator("voice")(_check_voice)


class DiscussionSetup(BaseModel):
    """A group discussion with AI participants, held before the interview."""

    topic_source: TopicSource = TopicSource.CHOOSE_AT_PLAN
    topic_id: IdStr | None = Field(
        default=None, description="Of the topic bank. Needed when the source is `bank`"
    )
    topic: TopicTitle = Field(
        default="",
        description="Needed when the source is `fixed`",
        examples=["Should remote work be the default for tech companies?"],
    )
    brief: Brief = Field(default="", description="Background the moderator reads out")
    category: TopicCategory = TopicCategory.BUSINESS
    format: DiscussionFormat = DiscussionFormat.FREE_FLOW
    minutes: Annotated[int, Field(ge=MIN_MINUTES, le=MAX_MINUTES)] = Field(
        default=DEFAULT_MINUTES, description="Part of the minutes of the interview"
    )
    conclusion: Conclusion = Conclusion.CANDIDATE_SUMMARISES
    moderator: ModeratorSetup | None = Field(
        default_factory=ModeratorSetup, description="Null: no moderator"
    )
    candidate_stance: CandidateStance = CandidateStance.FREE
    target_share_min: Annotated[int, Field(ge=5, le=80)] = 25
    target_share_max: Annotated[int, Field(ge=5, le=80)] = 35
    invite_after_seconds: Annotated[int, Field(ge=15, le=180)] = 45
    may_interrupt_candidate: bool = Field(
        default=True,
        description="Politely, after a long speech. Always off with extra time",
    )
    interrupt_candidate_after_seconds: Annotated[int, Field(ge=30, le=300)] = 60
    allow_one_sided: bool = Field(
        default=False, description="Allow a group without one side of the topic"
    )
    round_weight: Annotated[int, Field(ge=0, le=MAX_ROUND_WEIGHT)] = Field(
        default=DEFAULT_ROUND_WEIGHT,
        description="Share of the discussion in the score of the interview round, in "
        "percent. 0: the discussion is scored and shown, but does not count",
    )
    competency_weights: dict[Competency, Annotated[int, Field(ge=0, le=100)]] | None = (
        Field(
            default=None,
            description="Percent of each competency, all 8 together 100. Null: the "
            "standard of `GET /discussion-rubric`",
        )
    )
    participant_count: Annotated[
        int, Field(ge=MIN_PARTICIPANTS, le=MAX_PARTICIPANTS)
    ] = Field(
        default=DEFAULT_PARTICIPANTS,
        description="Only used when `participants` is empty",
    )
    participants: Annotated[
        list[ParticipantSetup], Field(max_length=MAX_PARTICIPANTS)
    ] = Field(default_factory=list, description="2 to 5, or empty: standard people")

    @model_validator(mode="after")
    def _fits_together(self) -> Self:
        if self.topic_source is TopicSource.FIXED and not self.topic:
            raise ValueError("Write the topic, or choose another source.")
        if self.topic_source is TopicSource.BANK and self.topic_id is None:
            raise ValueError("Choose a topic from the bank.")
        if self.target_share_min > self.target_share_max:
            raise ValueError("The target share must go from low to high.")
        weights = self.competency_weights
        if weights is not None:
            if set(weights) != set(Competency):
                raise ValueError("Give a weight for every competency.")
            if sum(weights.values()) != FULL_SHARE:
                raise ValueError("The weights of the competencies must add up to 100.")
        people = self.participants
        if len(people) == 1:
            raise ValueError("A discussion needs at least 2 AI participants.")
        everyone = [*people, *([self.moderator] if self.moderator else [])]
        for values, name in (
            ([one.name.casefold() for one in everyone if one.name], "name"),
            ([one.voice for one in everyone if one.voice], "voice"),
        ):
            if len(values) != len(set(values)):
                raise ValueError(f"Two people have the same {name}.")
        stances = {one.stance for one in people}
        has_both = {Stance.FOR, Stance.AGAINST} <= stances
        missing = len({Stance.FOR, Stance.AGAINST} - stances)
        can_be_filled = sum(one.stance is None for one in people) >= missing
        if people and not (self.allow_one_sided or has_both or can_be_filled):
            raise ValueError("Choose at least one person for and one against.")
        return self


class DiscussionPerson(BaseModel):
    name: str
    is_moderator: bool
    is_ai: bool = True


class DiscussionIntro(BaseModel):
    """What a candidate may know before the discussion. Never who takes which side."""

    topic: str
    brief: str
    minutes: int = Field(description="Part of the minutes of the interview")
    format: DiscussionFormat
    conclusion: Conclusion
    candidate_stance: CandidateStance
    people: list[DiscussionPerson]


class VoiceRead(BaseModel):
    code: str = Field(description="Send this as `voice`")
    label: str
    gender: Gender
    accent: Accent


class DiscussionChoices(BaseModel):
    voices: list[VoiceRead]
    standard: DiscussionSetup = Field(
        description="A complete setup with 3 participants, to start a form with"
    )
