from datetime import timedelta
from enum import StrEnum

# Open access without a test: the interview can start at once, for this long
OPEN_INTERVIEW_WINDOW = timedelta(days=3)


class TurnKind(StrEnum):
    QUESTION = "question"
    FOLLOW_UP = "follow_up"
    OWN_ANSWER = "own_answer"


MAX_HR_QUESTIONS = 2
MAX_DOMAIN_QUESTIONS = 3
MANAGER_QUESTIONS = 1
# When the candidate has no test answer to ask about
MANAGER_QUESTIONS_WITHOUT_OWN_ANSWER = 2
# A shorter answer gets the follow-up question
SHORT_ANSWER_WORDS = 14
MAX_ANSWER_LENGTH = 10_000

OWN_ANSWER_QUOTE_LENGTH = 200
OWN_ANSWER_QUESTION = (
    "This question is about your own test answer. Everyone who gave a written answer "
    "gets one, so it is not a sign of a problem. You wrote: “{quote}” Please "
    "explain this in your own words. Why did you answer this way?"
)
OWN_ANSWER_FOLLOW_UP = "Can you say a little more about how you came to this answer?"

MAX_WINDOW_LENGTH = timedelta(days=60)
MAX_MESSAGE_LENGTH = 5_000


class WindowState(StrEnum):
    UPCOMING = "upcoming"
    OPEN = "open"
    PASSED = "passed"


class AuditAction:
    WINDOW_CHANGED = "application.interview_window_changed"


class InterviewMessage:
    FETCHED = "Interview fetched successfully."
    ANSWER_SAVED = "Answer saved successfully."
    WINDOW_FETCHED = "Interview time fetched successfully."
    WINDOW_SAVED = "Interview time saved successfully."

    NO_QUESTIONS = "This interview has no questions yet. Please contact the company."
    FINISHED = "This interview is already finished."
    NEEDS_TEAM = (
        "Your interview stopped because the connection was lost for too long. The "
        "company will tell you what happens next. This is not counted against you."
    )
    NOT_CURRENT_TURN = (
        "This question is already answered. Load the interview again to continue."
    )
    REQUEST_ID_USED = "This request ID was already used for another question."

    CAMPAIGN_CLOSED = "This campaign is closed, so no interview can start."
    WITHDRAWN = "This person asked to delete their data, so no time can be offered."
    NOT_IN_INTERVIEW = "This candidate is not in the interview stage."
    NO_INTERVIEW_STEP = "There is no AI interview for this candidate."
    UNFINISHED_ATTEMPT = (
        "This candidate has already started. Let them continue, or offer a second try."
    )
    ALREADY_DONE = "This candidate has finished the interview. Offer a second try."
