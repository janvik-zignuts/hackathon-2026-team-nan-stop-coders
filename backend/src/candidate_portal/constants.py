from datetime import timedelta
from enum import StrEnum

from src.campaigns.constants import StepKind
from src.interviews.constants import WindowState

CANDIDATE_COOKIE = "verviq_candidate"
CANDIDATE_TOKEN_TYPE = "candidate"
CANDIDATE_SESSION_LIFETIME = timedelta(days=7)
# After the closing date of the campaign
LINK_LIFETIME = timedelta(days=30)
# The token follows a #, which browsers never send to a server, so it stays out of logs
PERSONAL_LINK_PATH = "/c#token="


class HelpType(StrEnum):
    EXTRA_TIME = "extra_time"
    TEXT_ONLY = "text_only"
    FEWER_CHECKS = "fewer_checks"
    HUMAN_INTERVIEW = "human_interview"
    NO_AGREEMENT = "no_agreement"
    OTHER = "other"


class HelpStatus(StrEnum):
    WAITING = "waiting"
    APPROVED = "approved"
    TALKING = "talking"
    ARRANGED = "arranged"


class DeletionStatus(StrEnum):
    ASKED = "asked"
    DONE = "done"


# For each client address. A college lab shares one address, so many people can apply
RATE_WINDOW = timedelta(hours=1)
APPLY_LIMIT = 400
LINK_LIMIT = 20
SESSION_LIMIT = 60
# Above this, addresses without a recent request are forgotten
RATE_LIMIT_MAX_KEYS = 10_000

MAX_WAITING_HELP_REQUESTS = 5
TEXT_MAX_LENGTH = 2000

# Takes the place of personal data. A decision's reason needs at least 5 characters
REMOVED = "Removed"
# `.invalid` is reserved, so an email to such an address never reaches anyone
REMOVED_EMAIL = "{id}@removed.invalid"


class ApplyStatus(StrEnum):
    CREATED = "created"
    CHECK_EMAIL = "check_email"


class FormField(StrEnum):
    """Form fields that are shown only when the campaign has a rule on them."""

    DEGREE = "degree"
    GRADUATION_YEAR = "graduation_year"
    MARKS_PERCENT = "marks_percent"
    EXPERIENCE_YEARS = "experience_years"
    LOCATION = "location"


class HelpAction(StrEnum):
    APPROVE = "approve"
    TALK = "talk"
    ARRANGE = "arrange"


HELP_STATUS_AFTER = {
    HelpAction.APPROVE: HelpStatus.APPROVED,
    HelpAction.TALK: HelpStatus.TALKING,
    HelpAction.ARRANGE: HelpStatus.ARRANGED,
}

# Approving switches this on for the application
APPROVED_SETTINGS = {
    HelpType.EXTRA_TIME: "extra_time",
    HelpType.TEXT_ONLY: "text_only",
    HelpType.FEWER_CHECKS: "camera_off",
}

# Sent when the team approves or arranges without its own words
DEFAULT_REPLIES = {
    HelpAction.APPROVE: "We approved your request. It counts from the next step you "
    "start.",
    HelpAction.ARRANGE: "You will talk to a person instead of the AI interviewer.",
}
LEFT_OUT_REASON = "An interview with a person was arranged."


class ProgressState(StrEnum):
    WAITING = "waiting"
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    DONE = "done"


class NextStepCode(StrEnum):
    APPLICATION_RECEIVED = "application_received"
    TEST_OPEN = "test_open"
    TEST_IN_PROGRESS = "test_in_progress"
    INTERVIEW_NOT_OPEN = "interview_not_open"
    INTERVIEW_OPEN = "interview_open"
    INTERVIEW_IN_PROGRESS = "interview_in_progress"
    INTERVIEW_TIME_PASSED = "interview_time_passed"
    INTERVIEW_STOPPED = "interview_stopped"
    WORK_TASK_OPEN = "work_task_open"
    WORK_TASK_IN_PROGRESS = "work_task_in_progress"
    DISCUSSION_NOT_OPEN = "discussion_not_open"
    DISCUSSION_OPEN = "discussion_open"
    DISCUSSION_TIME_PASSED = "discussion_time_passed"
    DISCUSSION_STOPPED = "discussion_stopped"
    DISCUSSION_IN_PROGRESS = "discussion_in_progress"
    CAMPAIGN_PAUSED = "campaign_paused"
    CAMPAIGN_CLOSED = "campaign_closed"
    HUMAN_INTERVIEW = "human_interview"
    NOTHING_TO_DO = "nothing_to_do"
    SELECTED = "selected"
    REJECTED = "rejected"


# An interview and a group discussion have their own rules, because they have a time
OPEN_CODES = {
    StepKind.TEST: NextStepCode.TEST_OPEN,
    StepKind.WORK_TASK: NextStepCode.WORK_TASK_OPEN,
}
RUNNING_CODES = {
    StepKind.TEST: NextStepCode.TEST_IN_PROGRESS,
    StepKind.INTERVIEW: NextStepCode.INTERVIEW_IN_PROGRESS,
    StepKind.WORK_TASK: NextStepCode.WORK_TASK_IN_PROGRESS,
    StepKind.GROUP_DISCUSSION: NextStepCode.DISCUSSION_IN_PROGRESS,
}
# A live call is open in the time that the team offered
CALL_CODES = {
    StepKind.INTERVIEW: {
        WindowState.UPCOMING: NextStepCode.INTERVIEW_NOT_OPEN,
        WindowState.OPEN: NextStepCode.INTERVIEW_OPEN,
        WindowState.PASSED: NextStepCode.INTERVIEW_TIME_PASSED,
    },
    StepKind.GROUP_DISCUSSION: {
        WindowState.UPCOMING: NextStepCode.DISCUSSION_NOT_OPEN,
        WindowState.OPEN: NextStepCode.DISCUSSION_OPEN,
        WindowState.PASSED: NextStepCode.DISCUSSION_TIME_PASSED,
    },
}
STOPPED_CODES = {
    StepKind.INTERVIEW: NextStepCode.INTERVIEW_STOPPED,
    StepKind.GROUP_DISCUSSION: NextStepCode.DISCUSSION_STOPPED,
}
CAN_START_CODES = frozenset(
    {
        *OPEN_CODES.values(),
        NextStepCode.INTERVIEW_OPEN,
        NextStepCode.DISCUSSION_OPEN,
    }
)

ASK_FOR_TIME = "Ask for another time"

# Heading, text and button. `{date}` is the first day of the interview time.
# Never says that someone is on hold, a score or a reason
NEXT_STEPS: dict[NextStepCode, tuple[str, str, str | None]] = {
    NextStepCode.APPLICATION_RECEIVED: (
        "We have your application",
        (
            "A person at the company will read it. You will get an email about the next "
            "step."
        ),
        None,
    ),
    NextStepCode.TEST_OPEN: (
        "Take your online test",
        "Choose a quiet time. We explain everything before the clock starts.",
        "Get ready",
    ),
    NextStepCode.TEST_IN_PROGRESS: (
        "Continue your online test",
        "Your answers are saved. The clock is still running.",
        "Continue",
    ),
    NextStepCode.INTERVIEW_NOT_OPEN: (
        "Your interview opens on {date}",
        (
            "You can join at any moment while it is open. You will talk to an AI "
            "interviewer, not a person."
        ),
        ASK_FOR_TIME,
    ),
    NextStepCode.INTERVIEW_OPEN: (
        "Join your AI interview",
        (
            "You will talk to an AI interviewer, not a person. Your camera and your voice "
            "are recorded. We explain everything before it starts."
        ),
        "Get ready",
    ),
    NextStepCode.INTERVIEW_IN_PROGRESS: (
        "Continue your AI interview",
        "You continue at the same question.",
        "Continue",
    ),
    NextStepCode.INTERVIEW_TIME_PASSED: (
        "The interview time has passed. You have not been rejected",
        "Ask for another time and the company will answer you.",
        ASK_FOR_TIME,
    ),
    NextStepCode.INTERVIEW_STOPPED: (
        "Your interview stopped. This is not counted against you",
        (
            "The connection was lost for more than 10 minutes. The company will tell you "
            "what happens next."
        ),
        None,
    ),
    NextStepCode.WORK_TASK_OPEN: (
        "Do your work task",
        (
            "You read what is needed and hand in your result. The clock starts when you "
            "open the task."
        ),
        "Get ready",
    ),
    NextStepCode.WORK_TASK_IN_PROGRESS: (
        "Continue your work task",
        "What you saved is still there. The clock is still running.",
        "Continue",
    ),
    NextStepCode.DISCUSSION_NOT_OPEN: (
        "Your group discussion opens on {date}",
        (
            "You can join at any moment while it is open. You will discuss a topic with "
            "AI participants, not with people."
        ),
        ASK_FOR_TIME,
    ),
    NextStepCode.DISCUSSION_OPEN: (
        "Join your group discussion",
        (
            "You will discuss a topic with AI participants, not with people. Your camera "
            "and your voice are recorded. We explain everything before it starts."
        ),
        "Get ready",
    ),
    NextStepCode.DISCUSSION_TIME_PASSED: (
        "The time of the group discussion has passed. You have not been rejected",
        "Ask for another time and the company will answer you.",
        ASK_FOR_TIME,
    ),
    NextStepCode.DISCUSSION_STOPPED: (
        "Your group discussion stopped. This is not counted against you",
        (
            "The connection was lost for more than 10 minutes. The company will tell you "
            "what happens next."
        ),
        None,
    ),
    NextStepCode.DISCUSSION_IN_PROGRESS: (
        "Continue your group discussion",
        "The discussion is still running.",
        "Continue",
    ),
    NextStepCode.CAMPAIGN_PAUSED: (
        "This job is paused",
        (
            "You cannot start a new step right now. You will get an email when it is open "
            "again."
        ),
        None,
    ),
    NextStepCode.CAMPAIGN_CLOSED: (
        "This job is closed",
        "No new step can be started. The company will contact you if there is news.",
        None,
    ),
    NextStepCode.HUMAN_INTERVIEW: (
        "You will talk to a person",
        (
            "The company arranged an interview with a person. The time is in your email, "
            "or the company will contact you about it."
        ),
        "Open the meeting",
    ),
    NextStepCode.NOTHING_TO_DO: (
        "Nothing to do for now",
        (
            "A person at the company is reviewing your application. You will get an email "
            "when there is news."
        ),
        None,
    ),
    NextStepCode.SELECTED: (
        "Good news",
        (
            "You are selected for this job. The company will contact you about what happens "
            "next."
        ),
        None,
    ),
    NextStepCode.REJECTED: (
        "Thank you",
        (
            "The company will not continue with your application this time. Thank you for "
            "your time and interest."
        ),
        None,
    ),
}


class AuditAction(StrEnum):
    APPLICATION_CREATED = "application.created"
    DATA_NOTICE_ACCEPTED = "application.data_notice_accepted"
    HELP_REQUESTED = "application.help_requested"
    HELP_ANSWERED = "application.help_answered"
    NEW_TIME_REQUESTED = "application.new_time_requested"
    DELETION_REQUESTED = "application.deletion_requested"
    DATA_DELETED = "application.data_deleted"


CANDIDATE_ACTOR = "candidate"


class PortalMessage:
    CAMPAIGN_FETCHED = "Campaign fetched successfully."
    APPLIED = "Your application was sent."
    CHECK_EMAIL = "Check your email. We sent a link to the address on file."
    LINK_REQUESTED = "If this email applied for this job, a new link is on its way."
    SESSION_STARTED = "Welcome back."
    LOGGED_OUT = "Logged out successfully."
    PAGE_FETCHED = "Page fetched successfully."
    NOTICE_ACCEPTED = "Data notice accepted."
    HELP_REQUESTED = "Your request was sent to the company."
    NEW_TIME_REQUESTED = "The company was asked for another time."
    DELETION_REQUESTED = "The company was asked to delete your data."
    HELP_ANSWERED = "Reply sent successfully."
    DELETIONS_LISTED = "Deletion requests fetched successfully."
    DATA_DELETED = "Personal data deleted successfully."
    DATA_DELETED_WITHOUT_FILE = (
        "Personal data deleted, but the resume file is still in storage. Please try "
        "again to remove it."
    )

    NOT_OPEN = "Applications are not open yet."
    PAUSED = "Applications are paused right now."
    CLOSED = "Applications are closed."
    LINK_NOT_VALID = "This link is not valid or has expired. Please ask for a new one."
    TOO_MANY_REQUESTS = "Too many requests. Please try again later."
    TOO_MANY_HELP_REQUESTS = (
        "The company has not answered your earlier requests yet. Please wait for a "
        "reply."
    )
    NO_TIME_TO_CHANGE = "You have no interview time that can change."
    HELP_ALREADY_ANSWERED = "This request was already answered."
    WITHDRAWN = "This person's data was deleted."

    FIELD_REQUIRED = "This field is required."
    ACCEPT_NOTICE = "Please confirm that you have read the data notice."
    ARRANGE_INSTEAD = "For an interview with a person, choose arrange and add a link."
