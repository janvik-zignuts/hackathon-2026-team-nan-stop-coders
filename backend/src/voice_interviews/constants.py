from enum import StrEnum

from src.campaigns.constants import InterviewerVoice


class InterviewStatus(StrEnum):
    SCHEDULED = "scheduled"
    LIVE = "live"
    COMPLETED = "completed"
    FAILED = "failed"


ENDED_STATUSES = (InterviewStatus.COMPLETED, InterviewStatus.FAILED)


class CompletionStatus(StrEnum):
    COMPLETED = "completed"
    FAILED = "failed"


class EndReason(StrEnum):
    COMPLETED = "completed"
    TIME_UP = "time_up"
    ABUSIVE = "abusive"
    CANDIDATE_LEFT = "candidate_left"
    CANDIDATE_PAUSED = "candidate_paused"
    CANDIDATE_ENDED = "candidate_ended"
    ERROR = "error"


class PlanItemStatus(StrEnum):
    """What the agent can report. An item starts as pending, but never goes back to it."""

    ASKED = "asked"
    SKIPPED = "skipped"


class Mode(StrEnum):
    PRACTICE = "practice"
    HIRING = "hiring"


class HintPolicy(StrEnum):
    NONE = "none"
    REPHRASE = "rephrase"
    ONE_NUDGE = "one_nudge"


class RoleType(StrEnum):
    HR = "hr"
    TECHNICAL = "technical"
    MANAGER = "manager"
    CULTURE = "culture"
    DOMAIN_EXPERT = "domain_expert"


class RoundType(StrEnum):
    CONVERSATION = "conversation"
    CODING = "coding"


class Difficulty(StrEnum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class PlanSourceType(StrEnum):
    BANK = "bank"
    RESUME = "resume"
    JD = "jd"


class QuestionSource(StrEnum):
    BANK = "bank"
    RESUME = "resume"
    JD = "jd"
    FOLLOW_UP = "follow_up"
    PROBE = "probe"


class Speaker(StrEnum):
    CANDIDATE = "candidate"
    AGENT = "agent"


class EventType(StrEnum):
    GUARDRAIL = "guardrail"
    SYSTEM = "system"


class RecordingStatus(StrEnum):
    RECORDING = "recording"
    READY = "ready"
    FAILED = "failed"
    REMOVED = "removed"


RECORDING_KEY = "recordings/{organisation_id}/{interview_id}.mp4"
# Recordings checked or deleted in one round of the worker
RECORDINGS_BATCH = 20


class AuditAction(StrEnum):
    STARTED = "interview.started"
    ENDED = "interview.ended"
    TRANSCRIPT_OPENED = "application.transcript_opened"
    RECORDING_OPENED = "application.recording_opened"


PLAN_INVALID_CATEGORY = "plan_invalid"
# Enough to find the problem, without a very long event
MAX_PLAN_ERRORS = 10

ROOM_PREFIX = "interview-"
# The agent uses its own sample plan when it gets this instead of an interview ID
FIXTURE_INTERVIEW = "fixture"
# Always the same, so a refreshed page replaces its old connection
CANDIDATE_IDENTITY = "candidate"


# Joining with less time than this left would only hear the greeting
MIN_CALL_SECONDS = 60
ANSWER_LIMIT_SECONDS = 150
# When the agent offers to repeat the question, and when it moves on
SILENCE_PROMPT_SECONDS = (12, 30)
VOICE_IDS = {
    InterviewerVoice.PRIYA: "flux-priya-en",
    InterviewerVoice.ROHAN: "flux-rohan-en",
    InterviewerVoice.FLORENCE: "flux-florence-en",
}
PLAN_LANGUAGE = "en"


class InterviewMessage:
    PLAN_FETCHED = "Interview plan fetched. The interview is live."
    QUESTION_SAVED = "Question saved."
    ANSWER_SAVED = "Answer saved."
    PLAN_ITEM_SAVED = "Plan item saved."
    TURNS_SAVED = "Transcript saved."
    EVENT_SAVED = "Event saved."
    ENDED = "The interview has ended."
    TRANSCRIPT_FETCHED = "Transcript fetched successfully."
    RECORDING_READY = "Recording ready."
    RECORDING_NOT_READY = "The recording is not ready yet. Try again in a moment."
    NO_RECORDING = "There is no recording of this call."
    VOICE_SESSION_READY = "The voice session is ready."

    INTERVIEW_NOT_FOUND = "The interview was not found."
    QUESTION_NOT_FOUND = "The question was not found in this interview."
    PLAN_ITEM_NOT_FOUND = "The plan item was not found in this interview."
    PLAN_INVALID = "The interview plan is missing or not valid."
    ALREADY_ENDED = "The interview has already ended."
    TIME_IS_UP = "The time for this interview is over. Please submit it."
    ALL_ANSWERED = "You have answered every question. Please submit the interview."
    ID_IN_USE = "This ID already belongs to another interview."
    UNKNOWN_REFERENCE = "The {name} does not belong to this interview."
