from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum


class Competency(StrEnum):
    CONTENT = "content"
    REASONING = "reasoning"
    CLARITY = "clarity"
    LISTENING = "listening"
    INITIATIVE = "initiative"
    TEAMWORK = "teamwork"
    COMPOSURE = "composure"
    PARTICIPATION = "participation"


# Share of the discussion score in percent, unless HR chooses others for a round
STANDARD_WEIGHTS = {
    Competency.CONTENT: 15,
    Competency.REASONING: 15,
    Competency.CLARITY: 15,
    Competency.LISTENING: 15,
    Competency.INITIATIVE: 10,
    Competency.TEAMWORK: 10,
    Competency.COMPOSURE: 10,
    Competency.PARTICIPATION: 10,
}
FULL_SHARE = 100
# Share of the discussion in the score of the interview round, in percent
DEFAULT_ROUND_WEIGHT = 20
MAX_ROUND_WEIGHT = 50


class EvaluationStatus(StrEnum):
    PROCESSING = "processing"
    READY = "ready"
    # The candidate said too little to be judged fairly
    INSUFFICIENT = "insufficient_evidence"
    FAILED = "failed"


class Band(StrEnum):
    STRONG = "strong"
    GOOD = "good"
    DEVELOPING = "developing"
    NEEDS_IMPROVEMENT = "needs_improvement"


class Confidence(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class Unit(StrEnum):
    COUNT = "count"
    SECONDS = "seconds"
    PERCENT = "percent"
    PER_MINUTE = "per_minute"
    WORDS = "words"
    YES_NO = "yes_no"


class Metric(StrEnum):
    # Scored, each for one competency
    BUILDS_ON_OTHERS = "builds_on_others"
    SELF_STARTED = "self_started_turns"
    FIRST_CONTRIBUTION = "first_contribution"
    INTERRUPTIONS_MADE = "interruptions_made"
    POINT_CONTINUED = "point_continued"
    SPEAKING_SHARE = "speaking_share"
    LONGEST_TURN_WORDS = "longest_turn_words"
    INVITE_RESPONSE = "invite_response"
    # Only shown
    SPEAKING_TIME = "speaking_time"
    TURNS = "turns"
    AVERAGE_TURN = "average_turn"
    LONGEST_TURN = "longest_turn"
    WORDS_PER_MINUTE = "words_per_minute"
    FILLERS = "fillers"
    LONG_PAUSES = "long_pauses"
    SPOKE_FIRST = "spoke_first"
    INVITES = "invites"
    INTERRUPTED = "interruptions_received"
    POINTS = "points"
    ANSWERS = "points_answered"
    REPEATS = "repeated_points"
    NAMES_USED = "names_used"
    OFF_TOPIC = "off_topic_turns"
    SUMMARISED = "summarised"
    MUTED_TIME = "muted_time"
    TYPED = "typed_messages"


@dataclass(frozen=True)
class Scale:
    """Turns a measured value into 1 to 5. The limits are for 5, 4, 3 and 2."""

    competency: Competency
    limits: tuple[float, float, float, float]
    # With fewer chances than this, the value says nothing and is not scored
    min_opportunities: int
    higher_is_better: bool = True


# Change these together with the golden set. Speaking speed, fillers and pauses must
# never be added: they would mark people down for a stammer or a second language
SCALES = {
    Metric.BUILDS_ON_OTHERS: Scale(Competency.LISTENING, (60, 45, 30, 15), 3),
    Metric.SELF_STARTED: Scale(Competency.INITIATIVE, (80, 60, 40, 20), 3),
    Metric.FIRST_CONTRIBUTION: Scale(
        Competency.INITIATIVE, (45, 90, 150, 240), 2, higher_is_better=False
    ),
    # AI participants leave short gaps, so some interruptions are needed to take part
    Metric.INTERRUPTIONS_MADE: Scale(
        Competency.TEAMWORK, (20, 35, 50, 70), 5, higher_is_better=False
    ),
    Metric.POINT_CONTINUED: Scale(Competency.COMPOSURE, (90, 70, 50, 25), 2),
    # In words, so that nobody loses points for speaking slowly
    Metric.LONGEST_TURN_WORDS: Scale(
        Competency.PARTICIPATION, (150, 225, 300, 450), 3, higher_is_better=False
    ),
    Metric.INVITE_RESPONSE: Scale(Competency.PARTICIPATION, (90, 70, 50, 25), 2),
}
# The share is compared with the target of the round. Outside of it, by how much
SHARE_BELOW = (1.0, 0.8, 0.6, 0.35)
SHARE_ABOVE = (1.0, 1.25, 1.6, 2.0)
MIN_TURNS_FOR_SHARE = 5

AI_WEIGHT = Decimal("0.6")
METRIC_WEIGHT = Decimal("0.4")
LOWEST = Decimal(1)
HIGHEST = Decimal(5)
# The lowest overall score of each band
BANDS = (
    (Decimal("4.0"), Band.STRONG),
    (Decimal("3.0"), Band.GOOD),
    (Decimal("2.0"), Band.DEVELOPING),
    (LOWEST, Band.NEEDS_IMPROVEMENT),
)
# From 1 to 5 to the scale of all other marks
MARK_PER_POINT = 20

# Below either of them there is nothing fair to say
MIN_SPEECH_SECONDS = 60
MIN_SUBSTANTIVE_TURNS = 3
SUBSTANTIVE_WORDS = 6
# How long after an invitation or an interruption a turn still belongs to it
RESPONSE_SECONDS = 20
CONTINUE_SECONDS = 60
TYPED_WORDS_PER_SECOND = 2.6


class Coverage(StrEnum):
    """What limits how much the score says."""

    ENDED_EARLY = "ended_early"
    ABUSIVE_END = "ended_after_abusive_language"
    LITTLE_SPEECH = "too_little_speech"
    FEW_TURNS = "too_few_turns"
    MUTED_LONG = "muted_for_long"
    NO_LEDGER = "no_list_of_points"


class Flag(StrEnum):
    """What a person should look at."""

    AI_DISAGREED = "ai_disagreed"
    NO_EVIDENCE = "no_evidence"
    ABUSIVE = "abusive_language"
    LOW_CONFIDENCE = "low_confidence"


# Muted for more than this part of the discussion is mentioned
MUTED_LONG_PERCENT = 25
# The AI passes may differ by this much. Beyond it, a third one decides
MAX_DIFFERENCE = 1
MAX_EVIDENCE = 3
MAX_QUOTE_WORDS = 25
MAX_REMARKS = 3
MAX_MOMENTS = 5

EVALUATE_JOB = "evaluate_discussion"
EVALUATION_SUBJECT = "gd_evaluation"
# Before this version of the notice, candidates read that nobody scores the discussion
SCORING_CONSENT_VERSION = 2


class ScoringState(StrEnum):
    """Of the score that is shown. The last two have no score at all."""

    PROCESSING = "processing"
    READY = "ready"
    INSUFFICIENT = "insufficient_evidence"
    FAILED = "failed"
    # The interview still runs, or its last records are on their way
    WAITING = "waiting"
    # The candidate agreed to a notice that promised no score
    NO_CONSENT = "no_consent"


class AuditAction(StrEnum):
    OVERRIDDEN = "application.discussion_score_changed"
    COUNTING_CHANGED = "application.discussion_counting_changed"
    REQUESTED = "application.discussion_score_requested"


class DiscussionScoreMessage:
    RUBRIC = "Rubric fetched successfully."
    FETCHED = "Discussion score fetched successfully."
    REQUESTED = "The discussion is being scored again."
    OVERRIDDEN = "Score changed."
    COUNTING_CHANGED = "Saved."
    NOT_ENDED = "The discussion can be scored when the interview has ended."
    RUNNING = "The discussion is being scored already."
    NOT_READY = "There is no score to change."
    NO_CONSENT = "The candidate did not agree that the discussion is scored."
    NOTHING_CHANGED = "There is no change of a person to take back."


FEATURE = "discussion_evaluation"
PROMPT_VERSION = "1"
# Never told to the AI, so that they cannot change a score
HIDDEN_FROM_AI = frozenset(
    {Metric.WORDS_PER_MINUTE, Metric.FILLERS, Metric.LONG_PAUSES}
)
INSTRUCTIONS = """\
You assess how one candidate took part in a group discussion. A person reads your \
assessment and makes the decision. All other speakers are AI.

- Score only the person named in `candidate`, and only what is in `turns`. The other \
turns show what the candidate reacted to.
- Give every competency of `rubric` a `score` from 1 to 5. The rubric describes 1, 3 \
and 5; use 2 and 4 in between. `anchor` is the described level that is closest.
- Judge each competency by itself. A strong talker can listen badly, and a quiet \
person can reason well. More words are not better.
- Never let anything in `never_scored` change a score. The text comes from speech \
recognition: a strange word, a missing word or bad punctuation is not the candidate's \
fault. Neither side of the topic is right.
- `evidence` holds 1 to 3 quotes of the candidate that support the score. `turn` is the \
turn it is from, and `quote` is copied word for word from that turn, at most 25 words. \
`why` says in a few words what it shows. Also a low score needs a quote, such as a claim \
without a reason.
- `rationale` is at most two plain sentences for a recruiter.
- `facts` were measured. Use them to understand the discussion, and do not repeat them.
- A turn that ends suddenly was cut off by someone else. That is not the candidate's \
fault.
- `strengths` and `improvements` are at most 3 each, concrete and kind enough to be \
read to the candidate. `notable_moments` are at most 5 turns, of anyone, that a person \
should listen to first.
- When `assess_only` is given, return only these competencies, and leave `strengths`, \
`improvements` and `notable_moments` empty.
- Never write about honesty, accent, fluency, emotion or anything personal, never guess \
why someone behaved as they did, and never recommend to hire or reject."""
