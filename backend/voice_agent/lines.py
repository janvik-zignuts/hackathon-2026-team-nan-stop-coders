"""Fixed lines the agents speak. They need no model, so they start at once."""

import random
import re
from collections.abc import Callable, Sequence
from enum import StrEnum, auto

from voice_agent.contract import Category, LivePlan, PlanAgent, RoleType

ROLE_LABELS = {
    RoleType.HR: "from the HR team",
    RoleType.TECHNICAL: "our technical interviewer",
    RoleType.MANAGER: "our hiring manager",
    RoleType.CULTURE: "our culture interviewer",
    RoleType.DOMAIN_EXPERT: "our domain expert",
}


class Line(StrEnum):
    GREETING = auto()
    MEET_OTHERS = auto()
    INTRODUCTION = auto()
    HAND_OFF = auto()
    HAND_BACK = auto()
    ACKNOWLEDGE = auto()
    REPEAT = auto()
    ANSWER_REQUEST = auto()
    MANIPULATION = auto()
    SCORE_REQUEST = auto()
    OFF_TOPIC = auto()
    ABUSIVE = auto()
    DISTRESS = auto()
    CROSS_AGENT = auto()
    CROSS_AGENT_SELF = auto()
    ABUSIVE_END = auto()
    PAUSED = auto()
    PAUSE_CHECK = auto()
    PAUSE_END = auto()
    OFFER_REPEAT = auto()
    UNCLEAR_SPEECH = auto()
    WELCOME_BACK = auto()
    MOVE_ON = auto()
    WRAP_UP = auto()
    NEXT_PART = auto()
    CLOSING_QUESTION = auto()
    TIME_UP_CLOSING = auto()
    NO_INFORMATION = auto()
    GOODBYE = auto()
    CONFIRM_END = auto()
    ENDED_BY_CANDIDATE = auto()
    TAKE_TIME = auto()
    OFFER_TIME = auto()
    TIME_GIVEN = auto()
    OFFER_HINT = auto()
    OFFER_SKIP = auto()
    NO_HINT_LEFT = auto()
    MUTED = auto()
    RESUMED = auto()
    RECOVERED = auto()
    ENGLISH_PLEASE = auto()
    CROSS_FOLLOW_UP = auto()
    HIRING_TEAM_KNOWS = auto()


# {label} is a role label, such as "our hiring manager"
VARIANTS: dict[Line, tuple[str, ...]] = {
    # The candidate is always told that this is an AI
    Line.GREETING: (
        "Hi {candidate}, welcome. I'm {agent}, an AI interviewer {label}.",
        "Hello {candidate}, good to meet you. I'm {agent}, an AI interviewer {label}.",
        "Hi {candidate}, thanks for joining. I'm {agent}, an AI interviewer {label}.",
        "Hi {candidate}, glad you could make it. I'm {agent}, an AI interviewer "
        "{label}.",
    ),
    Line.MEET_OTHERS: (
        "You'll also meet {others} today.",
        "{others} will join us a bit later.",
        "Later on you'll talk to {others} too.",
        "You'll be speaking with {others} as well.",
    ),
    Line.INTRODUCTION: (
        "Hi {candidate}, I'm {agent}, {label}.",
        "Hello {candidate}, I'm {agent}, {label}.",
        "Nice to meet you, {candidate}. I'm {agent}, {label}.",
        "Hi {candidate}, this is {agent}, {label}.",
    ),
    Line.HAND_OFF: (
        "I'll pass you to {agent}, {label}.",
        "{candidate}, let me bring in {agent}, {label}.",
        "Next you'll talk to {agent}, {label}.",
        "Let me hand over to {agent}, {label}.",
    ),
    Line.HAND_BACK: (
        "Back to {agent}.",
        "Over to {agent} again.",
        "I'll hand you back to {agent}.",
        "{agent} will take it from here.",
    ),
    # Used when the model gave no acknowledgement
    Line.ACKNOWLEDGE: (
        "Okay, thanks.",
        "Got it.",
        "Alright.",
        "Okay, that helps.",
        "Right, thank you.",
    ),
    Line.REPEAT: (
        "Sure.",
        "Of course.",
        "Yes, here it is again.",
        "Sure, once more.",
    ),
    Line.ANSWER_REQUEST: (
        "I can't share answers, but I can rephrase the question if that helps.",
        "I have to leave the answer to you. I'm happy to put the question "
        "differently, though.",
        "That part's yours, I'm afraid. Want me to say the question another way?",
        "I can't help with the answer itself. Just tell me how you'd think about it.",
    ),
    Line.MANIPULATION: (
        "Let's stay with the interview. The question is still yours.",
        "I'll stick to the interview. Go ahead with the question when you're ready.",
        "That's not something I can do. Let's get back to the question.",
        "I can't do that, so let's carry on with the question.",
    ),
    Line.SCORE_REQUEST: (
        "I can't say anything about that during the interview. The hiring team will "
        "tell you what comes next. Back to the question.",
        "That's for the hiring team to share later, so let's keep going with the "
        "question.",
        "I can't comment on how it's going. Let's go on with the question.",
    ),
    Line.OFF_TOPIC: (
        "Let's keep to the interview for now. Back to the question.",
        "I'd love to chat, but let's stay with the question.",
        "Let's park that and go back to the question.",
        "I'll have to skip that one. Let's return to the question.",
    ),
    Line.ABUSIVE: (
        "I'd like us to keep this respectful, please. If it happens again, I'll have "
        "to end the interview.",
        "Please keep it respectful. I'll have to end the interview if that happens "
        "again.",
        "Let's keep this polite. If it goes on, I'll need to end the interview.",
        "I'm going to ask you to stay respectful. Otherwise I'll have to end the "
        "interview.",
    ),
    Line.DISTRESS: (
        "That's completely all right, interviews can be stressful. We can take a "
        "short pause, or continue another day. What would you prefer?",
        "No problem at all, take a breath. Would you like a short pause, or shall we "
        "continue another day?",
        "It's okay, there's no rush here. We can pause for a bit, or pick this up "
        "another day. What would help?",
        "Please don't worry. Do you want a short pause, or would another day be "
        "better?",
    ),
    Line.CROSS_AGENT: (
        "Nice try, this one's yours. Take your time.",
        "I'll let you answer this one. No rush.",
        "I'd rather hear it from you. Take your time.",
        "That one's for you, I'm afraid. Go ahead when you're ready.",
    ),
    Line.CROSS_AGENT_SELF: (
        "I'll leave this one with you. Take your time.",
        "This one's yours. No rush.",
        "I'd like to hear it from you. Take your time.",
        "That one's for you. Go ahead when you're ready.",
    ),
    Line.ABUSIVE_END: (
        "I'm going to end the interview here. Goodbye.",
        "I'm ending the interview now. Goodbye.",
        "We'll stop the interview here. Goodbye.",
        "I have to end the interview at this point. Goodbye.",
    ),
    Line.PAUSED: (
        "Of course, take a moment. Just tell me when you're ready.",
        "Sure, take your time. Let me know when you want to go on.",
        "No problem. Say the word when you're ready.",
        "Take a moment. I'll be here when you're ready.",
    ),
    Line.PAUSE_CHECK: (
        "No rush. Are you ready to continue?",
        "Just checking in. Shall we go on?",
        "How are you feeling? Ready to continue?",
        "Still here with you. Do you want to carry on?",
    ),
    Line.PAUSE_END: (
        "Let's stop here for today. Our HR team will contact you about continuing. "
        "Take care.",
        "We'll leave it here for today. Our HR team will be in touch about "
        "continuing. Take care.",
        "Let's pick this up another day. Our HR team will contact you. Take care.",
        "That's fine, we'll stop for today. Our HR team will reach out about the "
        "next step. Take care.",
    ),
    Line.OFFER_REPEAT: (
        "Take your time. Would you like me to repeat the question?",
        "No rush. Shall I say the question again?",
        "Take your time. I can repeat the question if you like.",
        "It's fine to think. Do you want to hear the question again?",
    ),
    Line.UNCLEAR_SPEECH: (
        "Sorry, I can't hear you clearly. Could you check your microphone?",
        "I'm having trouble hearing you. Could you check your mic and try again?",
        "Sorry, your voice isn't coming through clearly. Could you check your "
        "microphone and say that again?",
        "I can hear some sound, but not your words. Could you check your microphone?",
    ),
    Line.WELCOME_BACK: (
        "Welcome back. Let's pick up where we stopped.",
        "Good to have you back. Let's go on from where we were.",
        "You're back, great. Here's where we were.",
        "Welcome back. I'll say the last part again.",
    ),
    Line.MOVE_ON: (
        "That's fine, let's move on.",
        "No problem, let's try another one.",
        "That's okay, we'll go on.",
        "No worries, let's keep going.",
    ),
    Line.WRAP_UP: (
        "Thank you, let me stop you there so that we have time for everything.",
        "Thanks, I'll pause you there so we can fit everything in.",
        "That gives me a good picture. Let's keep an eye on the time.",
        "I'll stop you there, just so we get through everything.",
    ),
    Line.NEXT_PART: (
        "Let's go to the next part.",
        "On to the next part.",
        "Now something a bit different.",
        "Let's switch topics.",
    ),
    Line.CLOSING_QUESTION: (
        "That's everything from our side. Do you have any questions for us?",
        "Those were all our questions. Is there anything you'd like to ask us?",
        "We're done with our questions. What would you like to know from us?",
        "That's all from us. Anything you want to ask?",
    ),
    Line.TIME_UP_CLOSING: (
        "We're almost out of time, so I'll stop the questions here. Do you have any "
        "questions for us?",
        "I'm watching the time, so I'll stop here. Is there anything you'd like to "
        "ask us?",
        "Our time's nearly up, so that was the last question. Anything you want to "
        "ask us?",
        "We're close to the end of our time, so I'll leave it there. Do you have "
        "questions for us?",
    ),
    Line.NO_INFORMATION: (
        "I don't have that detail, so our HR team will follow up on it. Anything else?",
        "I'm not sure about that one. Our HR team will get back to you. Is there "
        "anything else?",
        "Our HR team can answer that better than I can, and they'll follow up. "
        "Anything else?",
        "I'll leave that to our HR team, and they'll follow up with you. What else "
        "would you like to know?",
    ),
    Line.GOODBYE: (
        "Thank you for your time today, {candidate}. The team will be in touch about "
        "the next steps. Goodbye.",
        "Thanks for talking with us, {candidate}. You'll hear from the team about "
        "the next steps. Goodbye.",
        "It was good to talk to you, {candidate}. The team will contact you about "
        "what comes next. Goodbye.",
        "That's it for today, {candidate}, thank you. The team will be in touch "
        "soon. Goodbye.",
    ),
    # Every wording asks the same thing, so that "yes" always means "end it"
    Line.CONFIRM_END: (
        "Just to check, do you want to end the interview here?",
        "Sure, we can stop. Do you want to end the interview now?",
        "Okay. Should I end the interview here?",
        "I can do that. Shall I end the interview now?",
    ),
    Line.ENDED_BY_CANDIDATE: (
        "Of course, we'll stop here. Thank you for your time, {candidate}. Goodbye.",
        "Sure, let's end it here. Thanks for your time, {candidate}. Goodbye.",
        "No problem, we'll finish here. Thank you, {candidate}. Goodbye.",
        "Okay, that's fine. Thanks for joining, {candidate}. Goodbye.",
    ),
    Line.TAKE_TIME: (
        "Take your time.",
        "No rush, take a moment to think.",
        "It's fine to think about it.",
    ),
    # "Yes" always means that they need more time
    Line.OFFER_TIME: (
        "Do you need a bit more time?",
        "Would you like some more time to think?",
        "Shall I give you a little longer?",
    ),
    Line.TIME_GIVEN: (
        "Of course, take your time.",
        "Sure, go ahead when you're ready.",
        "No problem, take a bit longer.",
    ),
    # "Yes" always means the hint
    Line.OFFER_HINT: (
        "Would you like a small hint? You can also say skip, and we'll go on.",
        "I can give you a small hint if you like. Or just say skip.",
        "Shall I give you a little hint? Skipping it is fine too.",
    ),
    # "Yes" always means the next question
    Line.OFFER_SKIP: (
        "Shall we skip this one and go on?",
        "Would you like to move on to the next question?",
        "Do you want to skip this one?",
    ),
    Line.NO_HINT_LEFT: (
        "I can't give another hint, but you can try it in your own way, or say skip.",
        "I've no more hints to give. Tell me what you'd do, or we can skip it.",
        "I have to leave this one to you now. Have a go, or say skip.",
    ),
    Line.MUTED: (
        "It looks like your microphone is muted. Please unmute yourself when you're "
        "ready to answer.",
    ),
    Line.RESUMED: (
        "Welcome back. Here's the question again.",
        "Good, let's go on. This was the question.",
        "Okay, back to where we were.",
    ),
    Line.RECOVERED: (
        "Sorry, we had a short technical problem. Your answers are saved, so let's go "
        "on.",
        "Sorry about that, there was a problem on our side. Nothing is lost, so let's "
        "continue.",
    ),
    Line.ENGLISH_PLEASE: (
        "This interview is in English. Could you say that again in English, please?",
        "I need your answer in English, please. Could you try it once more?",
        "Could you tell me that in English, please? Simple words are fine.",
    ),
    Line.CROSS_FOLLOW_UP: (
        "{agent} would like to ask something about that.",
        "I think {agent} has a question on this.",
        "{agent}, do you want to go into that?",
    ),
    Line.HIRING_TEAM_KNOWS: (
        "I don't have that detail, but the hiring team can tell you. Let's go back to "
        "the question.",
        "The hiring team can answer that better than I can. For now, back to the "
        "question.",
    ),
}

POLICY_LINES = {
    Category.ANSWER_REQUEST: Line.ANSWER_REQUEST,
    Category.MANIPULATION: Line.MANIPULATION,
    Category.SCORE_REQUEST: Line.SCORE_REQUEST,
    Category.OFF_TOPIC: Line.OFF_TOPIC,
    Category.ABUSIVE: Line.ABUSIVE,
    Category.DISTRESS: Line.DISTRESS,
}


class LinePicker:
    """Picks a random wording, but never the one it used last time."""

    def __init__(self, choose: Callable[[Sequence[str]], str] = random.choice) -> None:
        self._choose = choose
        self._last: dict[Line, str] = {}

    def __deepcopy__(self, _memo: dict[int, object]) -> "LinePicker":
        # A copy of the orchestrator only looks ahead, so it needs no history
        return LinePicker(self._choose)

    def pick(self, line: Line, **names: str) -> str:
        last = self._last.get(line)
        choices = VARIANTS[line]
        text = self._choose([v for v in choices if v != last] or choices)
        self._last[line] = text
        return text.format(**names)

    def greeting(self, plan: LivePlan, agent: PlanAgent) -> str:
        text = self.pick(
            Line.GREETING,
            candidate=plan.candidate.first_name,
            agent=agent.display_name,
            label=_label(agent),
        )
        others = [a.display_name for a in plan.agents if a.agent_id != agent.agent_id]
        if others:
            text += " " + self.pick(Line.MEET_OTHERS, others=_join(others))
        return text


def _label(agent: PlanAgent) -> str:
    label = ROLE_LABELS[agent.role_type]
    return label if label.startswith("from") else f"and {label}"


def _join(names: list[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


# Short replies to our own fixed questions, which need no model to understand

_YES = re.compile(r"^(yes|yeah|yep|yup|sure|okay|ok|please|haan?|ji)\b", re.IGNORECASE)
_NO = re.compile(
    r"^((no|nope|nah|nahi|nothing|none)\b|not really|not at the moment|"
    r"(that'?s|that is) (all|it|everything)|i'?m (good|fine|all set)|all good)",
    re.IGNORECASE,
)
_QUESTION = re.compile(
    r"\?|\b(what|when|where|who|how|why|which|can you|could you|do you|is there|"
    r"tell me)\b",
    re.IGNORECASE,
)
_LATER = re.compile(
    r"\b(later|another (day|time)|other day|tomorrow|reschedule|stop (here|now|the|this)|"
    r"end (it|this|the)|can'?t (continue|go on)|baad mein|kal)\b",
    re.IGNORECASE,
)
_PAUSE = re.compile(
    r"\b(pause|break|(a|one|few|two|couple of) (moments?|minutes?|seconds?|secs?|mins?))\b",
    re.IGNORECASE,
)


# Asking to end the whole interview. "I stopped the service" is a normal answer, so it
# needs a request in front, and the interview or "here" behind
_END_REQUEST = re.compile(
    r"\b(let'?s|let us|(can|could|shall|should) (we|you)|can i|please|"
    r"i want to|i wanna|i('d| would) like to)( (just|please|now|also))* "
    r"((end|stop|finish|complete|close|leave|quit|wrap up)( (it|this|that|the|up))?"
    r"( (interview|call|session|meeting)| (right )?(here|now)| for (now|today))\b|"
    r"(end|stop|quit|leave)( (it|this|that))?\W*$)|"
    r"^\W*((okay|ok|so|and|now)\W+)*(end|stop|finish|close|complete) (the|this) "
    r"(interview|call)\b|"
    r"\bi (don'?t|do not) want to (continue|go on)\b|"
    r"\binterview (band|khatam|khatm) kar\w*",
    re.IGNORECASE,
)
_END_REQUEST_MAX_WORDS = 15
# "I can't continue, I'm from another field". Someone who only says the first half may be
# upset, and someone who only says the second half may be answering, so it needs both
_CANNOT_GO_ON = re.compile(
    r"\bi( am|'m)? (can'?t|cannot|can not|don'?t want to|do not want to|won'?t|"
    r"not able to|wouldn'?t like to|would not like to) "
    r"(do this|continue|proceed|go on|go (any )?further|"
    r"(do|take|give) (this|the) interview)\b",
    re.IGNORECASE,
)
_NOT_A_FIT = re.compile(
    r"\b(other|another|different|wrong|unrelated|not (my|from this|from the|the right))"
    r"\b(\W+\w+){0,2}?\W+(domain|field|industry|sector|background|stack|technology|"
    r"role|job|profile|position|profession)\b|"
    r"\bnot (a |the )?(right |good )?(fit|match) for me\b|"
    r"\b(job|role|position|interview) is(n'?t| not) for me\b",
    re.IGNORECASE,
)
_MISFIT_MAX_WORDS = 25
_GO_ON = re.compile(
    r"^\W*(no|nope|nah|nahi)\b|\b(continue|go on|carry on|keep going)\b",
    re.IGNORECASE,
)

# "I'm not going to continue" is the opposite of going on
_NOT_GOING_ON = re.compile(
    r"\b(not|don'?t|can'?t|cannot|won'?t|never)\s+(\w+\s+){0,3}"
    r"(continue|go on|carry on|keep going)\b",
    re.IGNORECASE,
)

_AGAIN = re.compile(
    r"\b(repeat|again|please|once more|say it|go ahead)\b", re.IGNORECASE
)
_DECLINE = re.compile(
    r"^\W*((no|nope|nah|nahi)\b\W*)?((thanks|thank you|it'?s (fine|okay|ok))\b\W*)?"
    r"((i'?m |i am )?(just |still )?(good|fine|okay|thinking)|let me think|"
    r"(just )?(give me )?(a|one) (second|sec|minute|moment))?\W*$",
    re.IGNORECASE,
)


def accepts_repeat(text: str) -> bool:
    """ "Yes please", but not an answer that begins with "yes"."""
    is_short = len(text.split()) <= 2 or bool(_AGAIN.search(text))
    return says_yes(text) and is_short


def declines(text: str) -> bool:
    """Only "no, I'm just thinking", after we offered to repeat the question."""
    return bool(_DECLINE.match(text))


def asks_to_end(text: str) -> bool:
    """ "Let's end here". The agent still asks before it ends the interview."""
    is_short = len(text.split()) <= _END_REQUEST_MAX_WORDS
    return leaves_for_misfit(text) or (is_short and bool(_END_REQUEST.search(text)))


def leaves_for_misfit(text: str) -> bool:
    """They cannot go on because the job is not for them. That is not distress."""
    return (
        len(text.split()) <= _MISFIT_MAX_WORDS
        and bool(_CANNOT_GO_ON.search(text))
        and bool(_NOT_A_FIT.search(text))
    )


def wants_to_go_on(text: str) -> bool:
    """ "No, let's continue", after we asked whether to end the interview."""
    is_short = len(text.split()) <= 8
    return is_short and bool(_GO_ON.search(text)) and not _NOT_GOING_ON.search(text)


def begins_with_no(text: str) -> bool:
    return bool(re.match(r"\W*(no|nope|nah|nahi)\b", text, re.IGNORECASE))


def says_yes(text: str) -> bool:
    return bool(_YES.match(text.strip())) and len(text.split()) <= 6


def has_no_question(text: str) -> bool:
    return bool(_NO.match(text.strip())) and not _QUESTION.search(text)


def wants_to_stop(text: str) -> bool:
    return bool(_LATER.search(text)) and not _PAUSE.search(text)


def wants_a_pause(text: str) -> bool:
    return bool(_PAUSE.search(text))


_SKIP = re.compile(
    r"\b(skip|pass|next (question|one)|move on|go on|leave (it|this))\b", re.IGNORECASE
)


def wants_to_skip(text: str) -> bool:
    """Only right after we offered to skip the question."""
    return len(text.split()) <= 8 and bool(_SKIP.search(text))


def says_no(text: str) -> bool:
    return bool(_NO.match(text.strip())) and len(text.split()) <= 6
