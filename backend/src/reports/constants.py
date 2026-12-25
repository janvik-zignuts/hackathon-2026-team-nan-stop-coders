from enum import StrEnum

# Scores and next actions are calculated, so sorting by them loads the whole campaign
MAX_COMPUTED_APPLICATIONS = 5000
MAX_EXPORT_ROWS = 5000
MAX_BOARD_CARDS = 200
MAX_HOME_ACTIONS = 50

STRENGTH_FROM = 80
EXPLORE_BELOW = 60


class ScoreStatus(StrEnum):
    COMPLETE = "complete"
    INCOMPLETE = "incomplete"
    NOT_STARTED = "not_started"


class ActionCode(StrEnum):
    """In the order of the home screen: what blocks a candidate comes first."""

    ANSWER_REQUEST = "answer_request"
    SESSION_STOPPED = "session_stopped"
    NEW_TIME_REQUESTED = "new_time_requested"
    MISSED_TIME = "missed_time"
    SET_INTERVIEW_TIME = "set_interview_time"
    REVIEW_APPLICATION = "review_application"
    ADD_RATINGS = "add_ratings"
    CHECK_WARNINGS = "check_warnings"
    MARK_ANSWERS = "mark_answers"
    NEXT_STEP = "next_step"
    FINAL_DECISION = "final_decision"
    SECOND_TRY_OPEN = "second_try_open"
    STEP_RUNNING = "step_running"
    STEP_WAITING = "step_waiting"
    DECIDED = "decided"
    WITHDRAWN = "withdrawn"


class ActionOwner(StrEnum):
    TEAM = "team"
    CANDIDATE = "candidate"
    NOBODY = "nobody"


# Everything else for the team needs a permission that interviewers do not have
INTERVIEWER_ACTIONS = frozenset({ActionCode.ADD_RATINGS, ActionCode.CHECK_WARNINGS})


class ApplicationSort(StrEnum):
    NEWEST = "newest"
    SCORE = "score"


class SkillGroup(StrEnum):
    STRENGTH = "strength"
    WORTH_EXPLORING = "worth_exploring"


class RequestKind(StrEnum):
    HELP_REQUEST = "help_request"
    SESSION_STOPPED = "session_stopped"
    NEW_TIME_REQUESTED = "new_time_requested"
    MISSED_TIME = "missed_time"
    DELETION_REQUEST = "deletion_request"


class AuditAction(StrEnum):
    ANSWERS_OPENED = "application.answers_opened"
    EXPORTED = "campaign.exported"


STEP_NAMES = {"test": "online test", "interview": "interview"}


class ReportMessage:
    APPLICATIONS_FETCHED = "Candidates fetched successfully."
    BOARD_FETCHED = "Board fetched successfully."
    APPLICATION_FETCHED = "Candidate fetched successfully."
    ANSWERS_FETCHED = "Answers fetched successfully."
    WARNINGS_FETCHED = "Warnings fetched successfully."
    RATINGS_FETCHED = "Ratings fetched successfully."
    NOTES_FETCHED = "Notes fetched successfully."
    DECISIONS_FETCHED = "Decisions fetched successfully."
    HISTORY_FETCHED = "History fetched successfully."
    EXPORT_CREATED = "Export created successfully."
    ACTIONS_FETCHED = "Actions fetched successfully."
