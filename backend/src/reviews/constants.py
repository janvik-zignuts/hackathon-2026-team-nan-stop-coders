from datetime import timedelta
from enum import StrEnum

from src.campaigns.constants import StepKind
from src.messages.constants import MessageTemplate

REASON_MIN_LENGTH = 5
REASON_MAX_LENGTH = 2000
NOTE_MAX_LENGTH = 5000
MESSAGE_MAX_LENGTH = 5000
BULK_MAX_PEOPLE = 200
# A continued session never has less time left than this
MIN_TIME_AFTER_CONTINUE = timedelta(minutes=5)
# How long a candidate has to come back. The clock is paused until then
RETURN_LIMIT_AFTER_CONTINUE = timedelta(hours=24)


class DecisionOutcome(StrEnum):
    MOVE_FORWARD = "move_forward"
    HOLD = "hold"
    END_HOLD = "end_hold"
    SELECT = "select"
    REJECT = "reject"


class BulkAction(StrEnum):
    MOVE_FORWARD = "move_forward"
    HOLD = "hold"
    REJECT = "reject"


# The email that tells the candidate about the round that opened
OPEN_TEMPLATES = {
    StepKind.TEST: MessageTemplate.TEST_OPEN,
    StepKind.INTERVIEW: MessageTemplate.INTERVIEW_INVITE,
    StepKind.WORK_TASK: MessageTemplate.WORK_TASK_OPEN,
    StepKind.GROUP_DISCUSSION: MessageTemplate.DISCUSSION_NEXT,
}


# Where the end of the interview time is in a request, for errors
WINDOW_END_FIELD = "body.window.ends_at"


class AuditAction(StrEnum):
    DECIDED = "application.decided"
    RATED = "application.rated"
    NOTE_ADDED = "application.note_added"
    NOTE_DELETED = "application.note_deleted"
    WARNING_REVIEWED = "application.warning_reviewed"
    MARK_CHANGED = "application.mark_changed"
    STEP_LEFT_OUT = "application.step_left_out"
    STEP_PUT_BACK = "application.step_put_back"
    SECOND_TRY_OFFERED = "application.second_try_offered"
    ATTEMPT_CONTINUED = "application.attempt_continued"
    ATTEMPT_ENDED = "application.attempt_ended"


class ReviewMessage:
    DECIDED = "Decision saved successfully."
    BULK_DONE = "The selected people were handled. Check each result."
    RATED = "Ratings submitted successfully."
    NOTE_ADDED = "Note added successfully."
    NOTE_DELETED = "Note deleted successfully."
    WARNING_REVIEWED = "Warning reviewed successfully."
    MARK_CHANGED = "Mark changed successfully."
    STEP_LEFT_OUT = "This step no longer counts for this candidate."
    STEP_PUT_BACK = "This step counts for this candidate again."
    SECOND_TRY_OFFERED = "Second try offered successfully."
    ATTEMPT_CONTINUED = "The candidate can continue now."
    ATTEMPT_ENDED = "The session was ended. The answers given count."

    # The standard text of this email says that it can be ignored
    CONTINUE_EMAIL = (
        "Hello,\n\nYou can now continue your interview at the same question. The clock "
        "starts again when you are back. Please come back within 24 hours."
    )

    # Problems
    APPLICATION_CHANGED = "Someone else changed this candidate first."
    ALREADY_DECIDED = "This candidate was already selected or rejected."
    WITHDRAWN = "This candidate's data was deleted on request."
    CONFIRMATION_NEEDED = (
        "Some warnings are not checked or the score is incomplete. Confirm that you "
        "want to decide now."
    )
    ALREADY_ON_HOLD = "This candidate is already on hold."
    NOT_ON_HOLD = "This candidate is not on hold."
    SELECT_TOO_EARLY = "Move this candidate to a step before selecting."
    CAMPAIGN_CLOSED = "The campaign is closed, so nobody can start a new step."
    STEP_UNFINISHED = (
        "This candidate has started a step and not finished it. Wait until it ends, or "
        "choose what happens to the stopped session."
    )
    NO_NEXT_STEP = "There is no step left. Select or reject this candidate."
    DIFFERENT_STEPS = (
        "These people do not all wait for the same next step. Select people who do."
    )
    BULK_PROBLEM = "This person could not be updated. Please try again."
    NOT_ASSIGNED = "Only teammates assigned to this campaign can rate its candidates."
    ALREADY_RATED = "You have already rated this candidate. Ratings are final."
    NOTHING_TO_RATE = "You can rate after the candidate finishes a step."
    ALREADY_LEFT_OUT = "This step is already left out for this candidate."
    LEFT_OUT = "This step is left out for this candidate. Put it back first."
    STEP_FINISHED = "This candidate finished the step, so it cannot be left out."
    STEP_RUNNING = "This candidate is taking the step now. Wait until it ends."
    LAST_STEP = "At least one step must count for this candidate."
    STEP_NOT_FINISHED = "A second try is possible after the first one has ended."
    SECOND_TRY_OPEN = "A second try for this step is already open."
    NOT_STOPPED = "This session is not waiting for the team."

    # Field problems
    WINDOW_REQUIRED = "Choose from when until when the candidate can join."
    NOTE_REQUIRED = "Write a note when the warning is a concern."
    RATE_EACH_SKILL = "Rate each skill of this campaign exactly once."
