"""Fixed lines of a group discussion. They need no model, so they start at once."""

import random
from collections.abc import Callable, Sequence
from enum import StrEnum, auto


class GdLine(StrEnum):
    WELCOME = auto()
    WELCOME_BY_PARTICIPANT = auto()
    TOPIC = auto()
    RULES = auto()
    STANCE_FOR = auto()
    STANCE_AGAINST = auto()
    OPENINGS = auto()
    YOUR_OPENING = auto()
    FIRST_SPEAKER = auto()
    TIME_WARNING = auto()
    INVITE = auto()
    NUDGE = auto()
    MUTED = auto()
    MUTED_AGAIN = auto()
    MUTED_TALKING = auto()
    NO_MICROPHONE = auto()
    HEARD_AGAIN = auto()
    YIELD = auto()
    WHY = auto()
    INTERRUPT_CANDIDATE = auto()
    HEAR_OTHERS = auto()
    ASK_SUMMARY = auto()
    NUDGE_SUMMARY = auto()
    THANKS = auto()
    THEN_INTERVIEW = auto()
    GOODBYE = auto()
    ABUSIVE = auto()
    ABUSIVE_END = auto()
    DISTRESS = auto()
    REDIRECT = auto()
    BACK_TO_TOPIC = auto()
    CARRY_ON = auto()
    WELCOME_BACK = auto()
    RECOVERED = auto()
    ENDED_BY_CANDIDATE = auto()


# {candidate}, {speaker} and {others} are names, {minutes} is a number
VARIANTS: dict[GdLine, tuple[str, ...]] = {
    # The candidate is always told that the others are AI
    GdLine.WELCOME: (
        (
            "Hi {candidate}, and welcome to the group discussion. I'm {speaker}, the "
            "moderator. With us today are {others}. Just so you know, all of us except you "
            "are AI."
        ),
        (
            "Hello {candidate}, good to have you here. I'm {speaker}, and I'll moderate. "
            "You'll be talking with {others}. We're all AI participants, and you're the "
            "only person in the room."
        ),
    ),
    GdLine.WELCOME_BY_PARTICIPANT: (
        (
            "Hi {candidate}, I'm {speaker}, and {others} are here too. We're all AI "
            "participants. There's no moderator today, so let's just get going."
        ),
    ),
    GdLine.TOPIC: (
        "Our topic is: {topic} {brief}",
        "Here's what we're discussing today: {topic} {brief}",
    ),
    GdLine.RULES: (
        (
            "We have about {minutes} minutes. Speak whenever you like, but let others "
            "finish."
        ),
        "We've got around {minutes} minutes. Jump in freely, and let each other finish.",
    ),
    GdLine.STANCE_FOR: ("{candidate}, for this one, please argue in favour.",),
    GdLine.STANCE_AGAINST: ("{candidate}, for this one, please argue against it.",),
    GdLine.OPENINGS: (
        (
            "Let's start with a short opening from everyone, about thirty seconds each. "
            "{first}, would you begin?"
        ),
    ),
    GdLine.YOUR_OPENING: (
        "{candidate}, what's your opening view?",
        "Over to you, {candidate}. Where do you stand?",
    ),
    GdLine.FIRST_SPEAKER: (
        "{first}, would you like to start?",
        "Who wants to begin? {first}, go ahead.",
    ),
    GdLine.TIME_WARNING: (
        "We have about two minutes left, so let's start moving towards a conclusion.",
        "Quick time check: about two minutes to go. Let's begin to wrap up.",
    ),
    GdLine.INVITE: (
        "{candidate}, we haven't heard from you for a bit. What's your take on this?",
        "I'd like to hear {candidate}'s view. What do you think?",
        "{candidate}, where do you stand on that last point?",
    ),
    GdLine.NUDGE: (
        "No pressure, {candidate}. Even a quick thought is fine.",
        "Take your time, {candidate}. Just a first reaction would help.",
    ),
    GdLine.MUTED: (
        "{candidate}, I think you're on mute.",
        "{candidate}, we can't hear you. It looks like you're muted.",
        "I'd love to hear {candidate} on this. Oh, you're on mute, {candidate}.",
    ),
    GdLine.MUTED_AGAIN: (
        (
            "Still on mute, {candidate}. The microphone button is on your screen. We'll "
            "carry on, so just jump in when you're ready."
        ),
        (
            "We still can't hear you, {candidate}. No problem, unmute and join in whenever "
            "you're ready."
        ),
    ),
    GdLine.MUTED_TALKING: (
        "Sorry, {candidate}, are you talking? You're on mute.",
        "Hang on, I think {candidate} is saying something. You're on mute, {candidate}.",
    ),
    GdLine.NO_MICROPHONE: (
        (
            "{candidate}, we don't get any sound from you. Could you check your "
            "microphone? We'll carry on in the meantime."
        ),
    ),
    GdLine.HEARD_AGAIN: (
        "There you are, we can hear you now. Go ahead, {candidate}.",
        "Got you now, {candidate}. Go ahead.",
    ),
    GdLine.YIELD: (
        "Sorry, go ahead, {candidate}.",
        "Oh, sorry, {candidate}. You first.",
    ),
    GdLine.WHY: (
        "Why do you say that, {candidate}?",
        "Can you say a bit more about that, {candidate}?",
        "What makes you think so, {candidate}?",
    ),
    GdLine.INTERRUPT_CANDIDATE: (
        "If I can come in here for a second, {candidate}.",
        "Sorry, {candidate}, can I just come in on that?",
    ),
    GdLine.HEAR_OTHERS: (
        "Thanks, {candidate}. Let's bring in {other}, who's been quiet.",
        "Good, thank you. {other}, what do you make of that?",
    ),
    GdLine.ASK_SUMMARY: (
        (
            "We're almost out of time. {candidate}, could you sum up our discussion in "
            "about a minute?"
        ),
        "Let's close here. {candidate}, would you summarise what we discussed?",
    ),
    GdLine.NUDGE_SUMMARY: (
        "Just the main points are enough, {candidate}.",
        "Take a moment, {candidate}. Two or three points are plenty.",
    ),
    GdLine.THANKS: (
        "Thank you, everyone. That was a good discussion.",
        "Thanks, all. That brings our discussion to an end.",
    ),
    GdLine.THEN_INTERVIEW: (
        "{candidate}, stay right here. Your interview starts in a moment.",
    ),
    GdLine.GOODBYE: ("Thanks for joining us, {candidate}. Goodbye.",),
    GdLine.ABUSIVE: (
        (
            "Let's keep this respectful, please. If it happens again, I'll have to end the "
            "session."
        ),
    ),
    GdLine.ABUSIVE_END: (
        "I asked for a respectful discussion, so I'm ending the session here. Goodbye.",
    ),
    GdLine.DISTRESS: (
        (
            "It's okay, {candidate}. Take a breath, there's no rush. You can press pause "
            "whenever you need a break, and join in again when you're ready."
        ),
    ),
    GdLine.REDIRECT: (
        "I can't help with that one. Let's stay with the topic.",
        "That's not something we can change here. Back to the discussion.",
    ),
    GdLine.BACK_TO_TOPIC: (
        "Let's come back to our topic, please.",
        "Interesting, but let's get back to the question we're discussing.",
    ),
    # When the model wrote nothing in time
    GdLine.CARRY_ON: (
        "Let me think about that for a second. What do the others say?",
        "I'd like to look at this from another side. Who wants to go on?",
    ),
    GdLine.WELCOME_BACK: ("Welcome back, {candidate}. Let's go on.",),
    GdLine.RECOVERED: (
        "Sorry, we had a short technical problem. Let's pick up where we were.",
    ),
    GdLine.ENDED_BY_CANDIDATE: (
        "Alright, {candidate}, we'll stop here. Thanks for joining. Goodbye.",
    ),
}


class GdLinePicker:
    """Never uses the same wording twice in a row."""

    def __init__(self, choose: Callable[[Sequence[str]], str] = random.choice) -> None:
        self._choose = choose
        self._last: dict[GdLine, str] = {}

    def pick(self, line: GdLine, **names: object) -> str:
        variants = VARIANTS[line]
        fresh = [text for text in variants if text != self._last.get(line)]
        text = self._choose(fresh or list(variants))
        self._last[line] = text
        return " ".join(text.format(**names).split())


def join_names(names: Sequence[str]) -> str:
    if len(names) < 2:
        return "".join(names)
    return f"{', '.join(names[:-1])} and {names[-1]}"
