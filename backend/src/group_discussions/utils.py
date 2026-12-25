"""Turns the choices of HR into the people and the round of a live discussion."""

import math
from collections.abc import Collection, Iterable
from uuid import NAMESPACE_URL, uuid5

from src.attempts.constants import EXTRA_TIME_FACTOR
from src.group_discussions.constants import (
    DEFAULT_PEOPLE,
    MAX_MINUTES,
    MIN_INTERVIEW_MINUTES,
    MIN_MINUTES,
    MODERATOR_NAME,
    MODERATOR_VOICE,
    NAMES,
    ROUND_NAME,
    VOICES,
    DiscussionVoice,
    TopicSource,
)
from src.group_discussions.schemas import (
    DiscussionChoices,
    DiscussionIntro,
    DiscussionPerson,
    DiscussionSetup,
    ModeratorSetup,
    ParticipantSetup,
    VoiceRead,
)
from voice_agent import contract as live_contract
from voice_agent.contract import Stance


def find_minutes(
    setup: DiscussionSetup, interview_minutes: int, *, has_extra_time: bool
) -> int:
    """Minutes of the discussion, or 0 when the interview has no room for one.

    `interview_minutes` already holds the extra time.
    """
    minutes = setup.minutes
    if has_extra_time:
        minutes = min(MAX_MINUTES, math.ceil(minutes * EXTRA_TIME_FACTOR))
    # HR can shorten the interview after the discussion was planned
    minutes = min(minutes, interview_minutes - MIN_INTERVIEW_MINUTES)
    return minutes if minutes >= MIN_MINUTES else 0


class _Free:
    """Hands out names and voices that nobody in this call has."""

    def __init__(self, names: Iterable[str], voices: Iterable[str]) -> None:
        self._names = {name.casefold() for name in names if name}
        self._voices = set(voices)

    def reserve(self, name: str, voice: str) -> None:
        """What HR chose must not be given to someone else before it is their turn."""
        if name:
            self._names.add(name.casefold())
        if voice:
            self._voices.add(voice)

    def voice(self, wanted: str) -> DiscussionVoice:
        if wanted in self._voices:
            gender = VOICES[wanted].gender
            wanted = min(
                (code for code in VOICES if code not in self._voices),
                key=lambda code: VOICES[code].gender is not gender,
            )
        self._voices.add(wanted)
        return VOICES[wanted]

    def name(self, wanted: str, voice: DiscussionVoice) -> str:
        fits = wanted and wanted.casefold() not in self._names
        if not fits:
            wanted = next(
                name
                for name in (
                    *NAMES[voice.gender],
                    *(name for names in NAMES.values() for name in names),
                )
                if name.casefold() not in self._names
            )
        self._names.add(wanted.casefold())
        return wanted


def _fill_stances(people: list[ParticipantSetup], *, one_sided: bool) -> list[Stance]:
    """Both sides first, then the standard of the place in the group."""
    chosen = {one.stance for one in people}
    missing = [
        side
        for side in (Stance.FOR, Stance.AGAINST)
        if side not in chosen and not one_sided
    ]
    stances = []
    for number, one in enumerate(people):
        if one.stance is not None:
            stances.append(one.stance)
        elif missing:
            stances.append(missing.pop(0))
        else:
            stances.append(DEFAULT_PEOPLE[number].stance)
    return stances


def choose_people(
    setup: DiscussionSetup, *, taken_names: Collection[str], seed: str
) -> tuple[
    live_contract.DiscussionModerator | None,
    list[live_contract.DiscussionParticipant],
]:
    """The people of the discussion. The same input always gives the same people.

    `taken_names` are the candidate and the interviewers, who must not be mixed up with
    them. The voices of the interviewers are never in the list.
    """
    chosen = setup.participants or [
        ParticipantSetup() for _ in range(setup.participant_count)
    ]
    free = _Free(taken_names, ())
    wanted = [
        (
            one.name or ("" if one.voice else default.name),
            one.voice or default.voice,
        )
        for one, default in zip(chosen, DEFAULT_PEOPLE, strict=False)
    ]
    own_voices = {one.voice for one in chosen if one.voice}
    own_names = {one.name.casefold() for one in chosen if one.name}

    moderator = None
    if setup.moderator is not None:
        lead = setup.moderator
        others = _Free(
            [*taken_names, *own_names, *(name for name, _ in wanted if name)],
            own_voices,
        )
        voice = others.voice(lead.voice or MODERATOR_VOICE)
        name = others.name(lead.name or ("" if lead.voice else MODERATOR_NAME), voice)
        free.reserve(name, voice.code)
        moderator = live_contract.DiscussionModerator(
            participant_id=_make_id(seed, "moderator"),
            display_name=name,
            voice=voice.model,
            tone=lead.tone,
        )

    stances = _fill_stances(chosen, one_sided=setup.allow_one_sided)
    # First those with a voice of their own, so that no standard one takes it
    order = sorted(range(len(chosen)), key=lambda n: not chosen[n].voice)
    voices = {number: free.voice(wanted[number][1]) for number in order}
    order.sort(key=lambda n: not chosen[n].name)
    names = {number: free.name(wanted[number][0], voices[number]) for number in order}
    participants = []
    for number, one in enumerate(chosen):
        default = DEFAULT_PEOPLE[number]
        participants.append(
            live_contract.DiscussionParticipant(
                participant_id=_make_id(seed, str(number)),
                display_name=names[number],
                voice=voices[number].model,
                tone=one.tone or default.tone,
                stance=stances[number],
                personality=one.personality or default.personality,
                verbosity=one.verbosity or default.verbosity,
                interrupt_tendency=one.interrupt_tendency or default.interrupt_tendency,
                knowledge=one.knowledge or default.knowledge,
                instructions=one.instructions,
            )
        )
    return moderator, participants


def _make_id(seed: str, part: str) -> str:
    return str(uuid5(NAMESPACE_URL, f"verviq:discussion:{seed}:{part}"))


def build_round(
    setup: DiscussionSetup,
    *,
    minutes: int,
    taken_names: Collection[str],
    seed: str,
    has_extra_time: bool,
) -> live_contract.DiscussionRound:
    moderator, participants = choose_people(setup, taken_names=taken_names, seed=seed)
    return live_contract.DiscussionRound(
        round_id=_make_id(seed, "round"),
        ord=0,
        name=ROUND_NAME,
        type=live_contract.RoundType.GROUP_DISCUSSION,
        duration_s=minutes * 60,
        topic=setup.topic,
        brief=setup.brief,
        category=setup.category,
        format=setup.format,
        conclusion=setup.conclusion,
        moderator=moderator,
        candidate_stance=setup.candidate_stance,
        target_share_min=setup.target_share_min,
        target_share_max=setup.target_share_max,
        invite_after_s=setup.invite_after_seconds,
        # Extra time is often given because someone needs longer to speak
        may_interrupt_candidate=setup.may_interrupt_candidate and not has_extra_time,
        interrupt_candidate_after_s=setup.interrupt_candidate_after_seconds,
        allow_one_sided=setup.allow_one_sided,
        participants=participants,
    )


def describe(
    setup: DiscussionSetup, *, minutes: int, taken_names: Collection[str], seed: str
) -> DiscussionIntro:
    moderator, participants = choose_people(setup, taken_names=taken_names, seed=seed)
    people = [
        DiscussionPerson(name=one.display_name, is_moderator=False)
        for one in participants
    ]
    if moderator is not None:
        people.insert(
            0, DiscussionPerson(name=moderator.display_name, is_moderator=True)
        )
    return DiscussionIntro(
        topic=setup.topic,
        brief=setup.brief,
        minutes=minutes,
        format=setup.format,
        conclusion=setup.conclusion,
        candidate_stance=setup.candidate_stance,
        people=people,
    )


def list_choices() -> DiscussionChoices:
    """Everything a form needs to begin with."""
    people = [
        ParticipantSetup(
            name=one.name,
            voice=one.voice,
            tone=one.tone,
            stance=one.stance,
            personality=one.personality,
            verbosity=one.verbosity,
            interrupt_tendency=one.interrupt_tendency,
            knowledge=one.knowledge,
        )
        for one in DEFAULT_PEOPLE[:3]
    ]
    return DiscussionChoices(
        voices=[
            VoiceRead(
                code=voice.code,
                label=voice.code.capitalize(),
                gender=voice.gender,
                accent=voice.accent,
            )
            for voice in VOICES.values()
        ],
        standard=DiscussionSetup(
            topic_source=TopicSource.CHOOSE_AT_PLAN,
            moderator=ModeratorSetup(name=MODERATOR_NAME, voice=MODERATOR_VOICE),
            participants=people,
        ),
    )
