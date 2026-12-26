from enum import StrEnum

from src.campaigns.constants import Proof, StepKind

# Handled by src/rounds/tasks.py
SUGGEST_ROUNDS_JOB = "suggest_rounds"
WRITE_ROUND_JOB = "write_round"
REWRITE_QUESTION_JOB = "rewrite_question"
CHECK_PROJECT_JOB = "check_project"
MATCH_ROUND_JOB = "match_round_request"

# Each way to prove a skill has one kind of round. A group discussion has no own proof: it
# can also check skills with `explain`
KIND_OF_PROOF: dict[Proof, StepKind] = {
    Proof.KNOW: StepKind.TEST,
    Proof.EXPLAIN: StepKind.INTERVIEW,
    Proof.MAKE: StepKind.WORK_TASK,
}
KIND_NAMES: dict[StepKind, str] = {
    StepKind.TEST: "Online test",
    StepKind.INTERVIEW: "AI interview",
    StepKind.WORK_TASK: "Work task",
    StepKind.GROUP_DISCUSSION: "Group discussion",
}
# What candidates can take today. Add a kind here once its candidate or scoring side is
# built: publishing opens for it, and AI starts to suggest it
RUNNABLE_KINDS = frozenset(StepKind)
QUESTION_KINDS = frozenset({StepKind.TEST, StepKind.INTERVIEW})

MIN_SUGGESTED_ROUNDS = 2
# A person can add more, up to MAX_ROUNDS
MAX_SUGGESTED_ROUNDS = 4
DEFAULT_PASS_MARK = 50
MAX_CRITERIA = 10
# Programs in one work task. AI suggests how many fit in the minutes, and HR decides
MAX_CODE_PROBLEMS = 3
MINUTES_PER_PROBLEM = 20
# Files that HR gives to the candidates of a work task
MAX_ATTACHMENTS = 5
REQUEST_MAX_LENGTH = 300
# One interview question with its answer and a follow-up
MINUTES_PER_QUESTION = 2
MAX_RESUME_QUESTIONS = 10


class SubmitAs(StrEnum):
    """How a candidate hands in a work task."""

    TEXT = "text"
    FILE = "file"
    LINK = "link"
    CODE = "code"
    # Several files, with tests and a live preview
    PROJECT = "project"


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
    CHECK_STARTED = "The hidden tests are being checked."
    QUESTION_STARTED = "AI is writing a new question."
    MATCH_STARTED = "AI is looking for a round that fits."
    MATCH_FETCHED = "Request fetched successfully."
    SAVED = "Round saved successfully."
    APPROVED = "Round approved successfully."
    REOPENED = "Round opened again."
    FINALISED = "Job finalised successfully."
    JOB_REOPENED = "Job opened again."
    TOPIC_NOT_FOUND = "This topic does not exist any more. Choose another one."

    INTERVIEW_SETUP_SAVED = "Interviewers saved successfully."

    NOT_AN_INTERVIEW = "Only an AI interview has interviewers."
    SKILLS_FIRST = "Approve the skills first."
    PLAN_FIRST = "Approve the rounds first."
    WRITTEN_IN_INTERVIEW = (
        "AI writes the questions of an interview while it runs. Nothing is prepared."
    )
    HAS_QUESTIONS = "This round has questions. Change those instead."
    NOT_A_PROJECT = "Only code and projects have tests to check."
    CHECK_NEEDS = "Add and save the hidden tests and a solution first."
    CHECK_NOT_AVAILABLE = "Code cannot run right now, so the tests cannot be checked."
    CHECK_RUNNING = "The tests are still being checked. Try again in a moment."
    FILE_UNKNOWN = "This file was not found. Please upload it again."
    WRONG_KIND = "This content does not fit this kind of round."
    SKILL_UNKNOWN = "This skill does not belong to this job."
    PROBLEM_UNKNOWN = "Choose a coding problem that this round has."
    NO_PROBLEMS = "Only a practical round has coding problems."
    NOT_CODE = (
        "This round is not a coding round. Change how candidates hand it in to code "
        "first."
    )
    SUBMIT_AS_ONLY_WORK_TASK = "Only a work task has a way to hand in the work."
    SUBMIT_AS_ALONE = (
        "Choose only code, only a project, or any of text, file and link together."
    )
    PROJECTS_NOT_READY = (
        "Projects are not available right now. Choose another way to hand in the work."
    )
    CODE_NOT_AVAILABLE = (
        "Code cannot be run right now, so AI cannot write coding problems."
    )
    NOT_READY = "This round is not complete yet."
    JOB_NOT_READY = "This job is not complete yet."
    PUBLISHED = "People can already apply for this job, so it stays finalised."
    ALL_WRITTEN = "Every round already has content."
