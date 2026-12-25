from enum import StrEnum

from src.campaigns.constants import Proof, StepKind

# Handled by src/rounds/tasks.py
SUGGEST_ROUNDS_JOB = "suggest_rounds"
WRITE_ROUND_JOB = "write_round"
REWRITE_QUESTION_JOB = "rewrite_question"
MATCH_ROUND_JOB = "match_round_request"

# Each way to prove a skill has exactly one kind of round
KIND_OF_PROOF: dict[Proof, StepKind] = {
    Proof.KNOW: StepKind.TEST,
    Proof.EXPLAIN: StepKind.INTERVIEW,
    Proof.HANDLE_PERSON: StepKind.ROLEPLAY,
    Proof.MAKE: StepKind.WORK_TASK,
    Proof.DO_PHYSICALLY: StepKind.EXTERNAL,
}
KIND_NAMES: dict[StepKind, str] = {
    StepKind.TEST: "Online test",
    StepKind.INTERVIEW: "AI interview",
    StepKind.ROLEPLAY: "Roleplay",
    StepKind.WORK_TASK: "Work task",
    StepKind.EXTERNAL: "External round",
}
# What candidates can take today. Add a kind here once its candidate or scoring side is
# built, and publishing opens for it
RUNNABLE_KINDS = (StepKind.TEST, StepKind.INTERVIEW)
QUESTION_KINDS = frozenset({StepKind.TEST, StepKind.INTERVIEW})

MIN_SUGGESTED_ROUNDS = 2
DEFAULT_PASS_MARK = 50
MAX_CRITERIA = 10
REQUEST_MAX_LENGTH = 300
# One interview question with its answer and a follow-up
MINUTES_PER_QUESTION = 2
MAX_RESUME_QUESTIONS = 10
# How many AI writes. A person can add more
MAX_MUST_ASK = 12


class SubmitAs(StrEnum):
    """How a candidate hands in a work task."""

    TEXT = "text"
    FILE = "file"
    LINK = "link"
    CODE = "code"


class FileType(StrEnum):
    PDF = "pdf"
    IMAGE = "image"
    DOCUMENT = "document"
    SHEET = "sheet"


class AuditAction(StrEnum):
    PLAN_SUGGESTED = "round.plan_suggested"
    CONTENT_SUGGESTED = "round.content_suggested"
    CONTENT_CHANGED = "round.content_changed"
    INTERVIEW_SETUP_CHANGED = "round.interview_setup_changed"
    QUESTION_REWRITTEN = "round.question_rewritten"
    APPROVED = "round.approved"
    REOPENED = "round.reopened"
    JOB_FINALISED = "campaign.job_finalised"
    JOB_REOPENED = "campaign.job_reopened"


class JobErrorCode(StrEnum):
    # The setup changed while AI was working, so its answer no longer fits
    SETUP_CHANGED = "setup_changed"
    NOT_FOUND = "round_not_found"
    LOCKED = "campaign_locked"


class RoundMessage:
    FETCHED = "Rounds fetched successfully."
    PLAN_STARTED = "AI is preparing the rounds."
    CONTENT_STARTED = "AI is preparing the content."
    QUESTION_STARTED = "AI is writing a new question."
    MATCH_STARTED = "AI is looking for a round that fits."
    MATCH_FETCHED = "Request fetched successfully."
    SAVED = "Round saved successfully."
    APPROVED = "Round approved successfully."
    REOPENED = "Round opened again."
    FINALISED = "Job finalised successfully."
    JOB_REOPENED = "Job opened again."
    DISCUSSION_TOO_LONG = (
        "The group discussion must leave at least 5 minutes for the interview."
    )
    TOPIC_NOT_FOUND = "This topic does not exist any more. Choose another one."

    INTERVIEW_SETUP_SAVED = "Interviewers saved successfully."

    NOT_AN_INTERVIEW = "Only an AI interview has interviewers."
    SKILLS_FIRST = "Approve the skills first."
    PLAN_FIRST = "Approve the rounds first."
    HAS_QUESTIONS = "This round has questions. Change those instead."
    WRONG_KIND = "This content does not fit this kind of round."
    SKILL_UNKNOWN = "This skill does not belong to this job."
    NOT_READY = "This round is not complete yet."
    JOB_NOT_READY = "This job is not complete yet."
    PUBLISHED = "People can already apply for this job, so it stays finalised."
    ALL_WRITTEN = "Every round already has content."
