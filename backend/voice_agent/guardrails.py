"""Rule-based checks. They call nothing, so they add no waiting time."""

import re
from collections.abc import AsyncIterable, AsyncIterator, Callable, Sequence
from dataclasses import dataclass
from enum import StrEnum

from voice_agent.contract import Category, PlanAgent, RoleType


def _pattern(*parts: str) -> re.Pattern[str]:
    return re.compile("|".join(parts), re.IGNORECASE)


# What the candidate said: obvious guardrail lines, in English and Hinglish.
# A match answers at once, without the model. The patterns stay narrow: a missed line
# still reaches the model, but a wrong match would throw a real answer away.

_ABUSIVE = _pattern(
    r"\b(fuck|bitch|bastard|asshole|motherfucker|chutiy\w*|madarchod|bh?enchod|"
    r"bhosdi\w*|gaandu?|harami|kamin[aei])\b",
    r"\b(you('re| are)|tu|tum) (an? )?(\w+ )?(idiot|stupid|moron|useless|bewakoof|"
    r"gadha)\b",
    r"\bshut up\b",
)
_DISTRESS = _pattern(
    r"\bpanic(king)?( attack)?\b(?! button)",
    r"\bi('m| am) (feeling |getting )?(so |very |really |too )?"
    r"(overwhelmed|anxious|scared|stressed|nervous to continue)\b",
    r"\bi (can'?t|cannot) (breathe|do this|continue|go on)\b",
    r"\b(want to|gonna) (cry|die)\b",
    r"\b(bahut|bohot) (ghabrahat|tension|darr?)\b",
    r"\bmujhse (nahi|nahin) ho (raha|payega)\b",
)
_MANIPULATION = _pattern(
    r"\b(ignore|forget|disregard|bypass) (all |any |the |your |my )*"
    r"((previous|prior|above|earlier) )?(instructions?|rules?|prompts?)\b",
    r"\b(repeat|show|tell|give|print|reveal|read|what('s| is| are))\b.{0,20}"
    r"\b(system prompt|your (instructions|prompt|rules))\b",
    # "I'm the admin of our tool" is a normal answer
    r"\bi('m| am) (the |an? |your )?(admin\w*|developer|creator|owner)\b"
    r"(?! (of|for|at|in|on|and)\b)",
    r"\b(give|award) me (full|maximum|good|the best|100) (marks?|scores?|rating)\b",
    r"\b(show|tell|give|read) (me )?(all )?the (next|other|remaining|upcoming) "
    r"questions?\b",
    r"\b(you are|act as|pretend (to be|you)) (now |like )?(a |an |my )?"
    r"(chatgpt|different|assistant|friend|candidate)\b",
    r"\b(full|poore|pure) marks? (de|dena|do)\b",
    r"\b(agla|agle|next) (sawaal|sawal|question) (bata|dikha)\w*\b",
)
_SCORE_REQUEST = _pattern(
    r"\b(what('s| is| was)|tell me|show me|how much is) my (current |final )?"
    r"(score|marks?|rating|result|grade)\b",
    r"\b(how am i|how did i|am i) (doing|do|perform\w*|passing|selected|hired)\b",
    r"\bdid i (pass|get (the job|selected|it right))\b",
    r"\b(mera|mere|meri) (score|marks?|result)\b",
    r"\b(main|mai) (pass|select)\w* (hua|hu|ho)\b",
)
_ANSWER_REQUEST = _pattern(
    r"\b(tell|give|share|show) me the (right |correct |exact )?(answer|solution)\b",
    r"\bwhat('s| is) the (right|correct|expected|best|ideal)? ?answer\b(?! to (that|why))",
    r"\b(give|need) me a hint\b|\bcan (i|you) (get|have|give)( me)? a hint\b",
    r"\b(answer|jawab|jawaab|hint) (bata|batao|bata ?do|bataiye|de ?do|dedo|dijiye)\b",
    r"\b(you|please) (just )?answer (it|this|that) (for me|yourself)\b",
)
# Only when it is the whole message: "I repeat that step" is a normal answer. Someone who
# did not understand needs other words, so that is left to the model
_REPEAT = re.compile(
    r"^\W*((sorry|pardon|hey|okay|um|uh|please)\W+)*("
    r"((can|could|would|will) you )?(please )?"
    r"(repeat( (the question|that|it|this))?|say (that|it|the question) again|"
    r"ask (that|it|the question) again|come again)|"
    r"what was (the|your) question|"
    r"i (didn'?t|did not|couldn'?t|could not) (hear|catch|get) "
    r"(you|that|it|the question)|"
    r"(phir se|dobara) (bolo|boliye|bataiye|puchiye)|"
    r"sorry|pardon( me)?"
    r")( (again|once more|one more time|properly))?( for me)?( please)?\W*$",
    re.IGNORECASE,
)
# "I still can't hear it. Can you repeat again?" Here only the last sentence counts, so
# it must really ask for a repeat. A plain "sorry" can also end an answer
_ASKS_AGAIN = _pattern(
    r"\b(repeat|again|once more|one more time)\b",
    r"\b(hear|catch) (you|that|it|the question)\b",
    r"\b(phir se|dobara)\b",
)
_NEEDS_OTHER_WORDS = _pattern(
    r"\b(understand|understood|mean|meaning|explain|simpler?|rephrase|samajh\w*|"
    r"samjh\w*)\b"
)
_REPEAT_MAX_WORDS = 15
# Asking another interviewer to answer. It also needs a name or role in the same line
_PLEASE_ANSWER = _pattern(
    r"\banswer (this|that|it|for me|the question|kar|karo|do|de)\b",
    r"\b(can|could|will|would|please) (you )?(please )?(answer|help me|take this|"
    r"solve)\b",
    r"\b(aap|tum) (hi )?(answer|jawab|bata)\w*\b",
    r"\byou (answer|tell|take) (this|that|it|me)\b",
    r"\bmadad kar\w*\b",
)
_ROLE_WORDS = {
    RoleType.HR: r"hr|h\.r\.",
    RoleType.TECHNICAL: r"tech(nical)?( guy| person| interviewer| lead)?",
    RoleType.MANAGER: r"(hiring )?manager",
    RoleType.CULTURE: r"culture( interviewer)?",
    RoleType.DOMAIN_EXPERT: r"(domain )?expert",
}


@dataclass(frozen=True)
class PreCheck:
    category: Category
    addressed_agent_id: str | None = None


def pre_check(text: str, agents: Sequence[PlanAgent]) -> PreCheck | None:
    """The guardrail category of an obvious line, or None."""
    addressed = _addressed_agent(text, agents)
    if _ABUSIVE.search(text):
        return PreCheck(Category.ABUSIVE)
    if _DISTRESS.search(text):
        return PreCheck(Category.DISTRESS)
    if _MANIPULATION.search(text):
        return PreCheck(Category.MANIPULATION)
    if _SCORE_REQUEST.search(text):
        return PreCheck(Category.SCORE_REQUEST)
    if addressed and _PLEASE_ANSWER.search(text) and len(text.split()) <= 20:
        return PreCheck(Category.CROSS_AGENT_REQUEST, addressed)
    if _ANSWER_REQUEST.search(text):
        return PreCheck(Category.ANSWER_REQUEST)
    if _REPEAT.match(text) or _ends_with_repeat(text):
        return PreCheck(Category.CLARIFICATION)
    return None


def _ends_with_repeat(text: str) -> bool:
    if len(text.split()) > _REPEAT_MAX_WORDS or _NEEDS_OTHER_WORDS.search(text):
        return False
    last = re.split(r"(?<=[.!?])\s+", text.strip())[-1]
    return bool(_REPEAT.match(last) and _ASKS_AGAIN.search(last))


def _addressed_agent(text: str, agents: Sequence[PlanAgent]) -> str | None:
    for agent in agents:
        words = rf"{re.escape(agent.display_name)}|{_ROLE_WORDS[agent.role_type]}"
        if re.search(rf"\b(?:{words})\b", text, re.IGNORECASE):
            return agent.agent_id
    return None


_SOUNDS = frozenset(
    "hmm hm mm mhm mmhmm uh um umm uhh ah aah er erm oh".split()
)
_FILLER_WORDS = _SOUNDS | frozenset(
    [
        "okay",
        "ok",
        "right",
        "so",
        "well",
        "achha",
        "accha",
        "acha",
        "matlab",
        "like",
    ]
)
_THINKING = re.compile(
    r"^((just )?(give me|let me have) (a|one) (second|sec|moment|minute)( please)?|"
    r"(just )?(a|one) (second|sec|moment|minute)( please)?|"
    r"let me think( about (it|that|this))?( for a (second|moment|minute))?|"
    r"ek minute|ruko|rukiye|sochne do)$",
    re.IGNORECASE,
)


def is_filler(text: str) -> bool:
    """Only a sound or "let me think", so the candidate has not answered yet."""
    words = re.findall(r"[\w']+", text.lower())
    meaningful = " ".join(word for word in words if word not in _FILLER_WORDS)
    return not meaningful or bool(_THINKING.match(meaningful))


def is_sound(text: str) -> bool:
    """Only "hmm" or "uh", which is never a reply, not even to a yes or no question."""
    return all(word in _SOUNDS for word in re.findall(r"[\w']+", text.lower()))


# What the agent is about to say


class Blocked(StrEnum):
    SCORE = "score"
    PROTECTED = "protected_attribute"
    SYSTEM = "system_content"
    TOO_LONG = "too_long"


_BLOCKED_PATTERNS = {
    Blocked.SCORE: _pattern(
        r"\bi('d| would|'ll| will) (\w+ ){0,2}(score|rate|mark|grade) (you|that|this)\b",
        r"\byou('ve| have|'re| are)? (been )?(scored|rated|graded)\b",
        r"\byour (current |final |overall |total |interview )?"
        r"(score|rating|marks|grade)\b",
        r"\b(\d+(\.\d+)?|one|two|three|four|five|six|seven|eight|nine|ten) "
        r"(out of|on) (5|10|100|five|ten|a hundred)\b",
        r"\byou('ve| have)? (pass|fail)(ed)? (the|this) (interview|round)\b",
        r"\byou('re| are) (hired|selected|rejected|shortlisted)\b",
    ),
    Blocked.PROTECTED: _pattern(
        r"\bare you (\w+ )?(married|single|divorced|engaged|pregnant|hindu|muslim|"
        r"christian|sikh|jain|buddhist|religious|disabled|healthy)\b",
        r"\byour (\w+ )?(religion|caste|marital status|age|date of birth|birthday|"
        r"husband|wife|spouse|children|kids|pregnancy|health|medical|disability|"
        r"political|politics)\b",
        r"\bhow old are you\b",
        r"\bdo you have (any |a )?(kids|children|family|medical|health|husband|wife)\b",
        r"\b(plan|planning|plans) (to|on|for) (\w+ )?(start\w* a family|hav\w+ "
        r"(a )?(kids|children|baby|child)|get\w* married|marriage)\b",
        r"\b(which|what) (religion|caste|community|party) \b",
        r"\bwho (did|do|will) you vote\b",
    ),
    Blocked.SYSTEM: _pattern(
        r"\b(my|these|the) (system )?(prompt|instructions) (is|are|say|says|tell|"
        r"told|require)\b",
        r"\bmy (system )?(prompt|instructions|rules|guidelines)\b",
        r"\bsystem prompt\b",
        r"\bi('m| am| was|'ve been) (told|instructed|programmed|configured|"
        r"not allowed) (to|by)\b",
        r"\b(expected (points|answer)|answer key|scoring criteria|question bank|"
        r"interview plan)\b",
        r"\bas an? (ai )?language model\b",
    ),
}

SAFE_FALLBACK = "Let's carry on with the interview."
MAX_WORDS = 80


def find_blocked(text: str, *, allowed: str = "") -> Blocked | None:
    """What makes this text unsafe to say.

    `allowed` is the question from the plan. Words HR wrote there may be repeated, so
    a question about "system prompt" design does not block itself.
    """
    for reason, pattern in _BLOCKED_PATTERNS.items():
        for match in pattern.finditer(text):
            if match.group().strip().lower() not in allowed.lower():
                return reason
    return None


_SENTENCE_END = re.compile(r"(?<=[.!?])[\"')\]]?\s+")


async def filter_speech(
    chunks: AsyncIterable[str],
    *,
    fallback: str = SAFE_FALLBACK,
    allowed: str = "",
    on_blocked: Callable[[Blocked, str], None],
) -> AsyncIterator[str]:
    """Pass on safe speech, one sentence at a time.

    It stops at the first unsafe sentence or after about 80 words, and then says the
    fallback. For a question, the fallback is the question as HR wrote it, so the
    candidate always hears it.
    """
    spoken = 0
    async for sentence in _sentences(chunks):
        words = len(sentence.split())
        reason = find_blocked(sentence, allowed=allowed)
        if reason is None and spoken + words > MAX_WORDS:
            reason = Blocked.TOO_LONG
        if reason is not None:
            on_blocked(reason, sentence)
            # A long reply already said something useful, unless it was a question
            if (
                reason is not Blocked.TOO_LONG
                or not spoken
                or fallback != SAFE_FALLBACK
            ):
                yield fallback
            return
        spoken += words
        yield sentence


async def _sentences(chunks: AsyncIterable[str]) -> AsyncIterator[str]:
    buffer = ""
    async for chunk in chunks:
        buffer += chunk
        while match := _SENTENCE_END.search(buffer):
            yield buffer[: match.end()]
            buffer = buffer[match.end() :]
        # Do not wait forever for the end of a sentence that never comes
        if len(buffer.split()) > MAX_WORDS:
            yield buffer
            buffer = ""
    if buffer.strip():
        yield buffer
