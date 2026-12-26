from datetime import timedelta
from enum import StrEnum


class SessionStatus(StrEnum):
    # The candidate has a room, but no interviewer has started yet
    READY = "ready"
    LIVE = "live"
    FINISHED = "finished"
    # Stopped by a technical problem. A person decides how it goes on
    FAILED = "failed"
    NO_SHOW = "no_show"


RUNNING_STATUSES = (SessionStatus.READY, SessionStatus.LIVE)


class RecordingMode(StrEnum):
    """The same values as in the live contract."""

    OFF = "off"
    AUDIO = "audio"
    VIDEO = "video"


class InterviewPlace(StrEnum):
    # On the candidate's own computer
    VIRTUAL = "virtual"
    # At the company, on one computer for each interviewer
    IN_PERSON = "in_person"


class DiscussionChoice(StrEnum):
    # What the interview round of the campaign says
    USE_ROUND = "use_round"
    OFF = "off"
    CUSTOM = "custom"


class EvaluationStatus(StrEnum):
    NONE = "none"
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"


class ReviewResult(StrEnum):
    CONCERN = "concern"
    NO_PROBLEM = "no_problem"
    NOT_SURE = "not_sure"


class InvitationState(StrEnum):
    UPCOMING = "upcoming"
    OPEN = "open"
    # The interview goes on, so they can join again
    RUNNING = "running"
    STOPPED = "stopped"
    FINISHED = "finished"


class LinkUnavailableReason(StrEnum):
    # Never created, or withdrawn
    NONE = "none"
    # The interview has ended or stopped, or its time has passed
    CLOSED = "closed"
    # Made before links could be read again, or with another SECRET_KEY
    NOT_RECOVERABLE = "not_recoverable"
    # Held at the company. Only the hiring team uses the code, so there is no link
    IN_PERSON = "in_person"


class BrowserEvent(StrEnum):
    """What the page notices. It can never see the whole computer."""

    PAGE_HIDDEN = "page_hidden"
    PAGE_VISIBLE = "page_visible"
    WINDOW_BLURRED = "window_blurred"
    FULLSCREEN_LEFT = "fullscreen_left"
    CONNECTION_LOST = "connection_lost"
    CONNECTION_BACK = "connection_back"
    MICROPHONE_BLOCKED = "microphone_blocked"
    CAMERA_BLOCKED = "camera_blocked"
    DEVICE_REMOVED = "device_removed"
    SHARE_STARTED = "screen_share_started"
    SHARE_STOPPED = "screen_share_stopped"
    # Only that something was pasted, never the text
    PASTE = "paste"
    MICROPHONE_MUTED = "microphone_muted"


# Worth a look by a person. The others only explain what happened in the call
INTEGRITY_EVENTS = frozenset(
    {
        BrowserEvent.PAGE_HIDDEN,
        BrowserEvent.WINDOW_BLURRED,
        BrowserEvent.FULLSCREEN_LEFT,
        BrowserEvent.PASTE,
    }
)
# These can come many times a minute, so a repeated one says nothing new
REPEATED_EVENTS = frozenset({BrowserEvent.PASTE, BrowserEvent.MICROPHONE_MUTED})
REPEAT_AFTER = timedelta(seconds=10)


class ExportFormat(StrEnum):
    JSON = "json"
    TEXT = "text"


# No 0, O, 1, I or L, because people read the code from an email and type it
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 6
CODE_TRIES = 5
INVITATION_PATH = "/interview/"

# Holds the invitation, so the cookie of a replaced one stops working
INTERVIEW_COOKIE = "voice_interview"
# 2: the group discussion is scored. 3: people can watch live, and camera checks.
# 4: video and voice are always recorded
CONSENT_VERSION = 4
# How early the waiting room opens before the interview time
EARLY_ARRIVAL = timedelta(minutes=30)
MIN_MINUTES = 5
MAX_MINUTES = 90
MAX_OWN_QUESTIONS = 10
MAX_ADDRESS_LENGTH = 500
MAX_ROOM_NAME_LENGTH = 100
# In person, each interviewer needs a computer, and there are three
MAX_STATIONS = 3
MAX_EVENTS_PER_REQUEST = 50
MAX_EVENTS_PER_SESSION = 1000

# After a crash, another agent process goes on with the interview for this long
LEASE_SECONDS = 30
# Agents for one interview. After this many, something is wrong with it
MAX_CLAIMS = 6
RECOVERY_WINDOW = timedelta(minutes=10)
# A room that was opened, but that no interviewer ever joined
START_LIMIT = timedelta(minutes=15)

OPEN_LIMIT = 30
SESSION_LIMIT = 120
# How often the page asks whether the interviewer is on the way
SCAN_CHECK_SECONDS = 5

# An interview whose recording could not start. They can join again to try once more
RECORDING_FAILED = "recording_failed"
# After this many tries, a person decides how it goes on
RECORDING_TRIES = 3

EVALUATE_JOB = "evaluate_interview"
REMOVED_REASON = "data_deleted"
SESSION_SUBJECT = "voice_session"
SWEEP_BATCH = 100

EVALUATION_FEATURE = "interview_evaluation"
EVALUATION_PROMPT_VERSION = "1"
EVALUATION_INSTRUCTIONS = """\
You assess the transcript of a job interview for a person who makes the decision.

- Judge only what the candidate said about the question and the skill. Never judge \
accent, grammar, voice, appearance, emotion, confidence, hesitation or any personal \
characteristic.
- `level` is strong, adequate, limited or not_shown. Use not_shown when there is no \
answer, and say so in `missing`.
- Every level except not_shown needs `evidence`: an exact quote from the answer, copied \
word for word. Without a quote, use not_shown.
- A question can come without expected points. Then judge how concrete and relevant the \
answer is for the skill, and never invent an answer key.
- When the answer was not in English, was cut off, or could not be heard, say that in \
`limitations` instead of guessing.
- `used_hint` is given to you. Mention it neutrally in `reason`; it is not a fault.
- Never write that the candidate cheated or lied, and never recommend to hire or reject.
- `summary` is at most five plain sentences in English about what was shown and what is \
still open."""


class AuditAction(StrEnum):
    INVITED = "application.voice_interview_invited"
    REVOKED = "application.voice_interview_revoked"
    CONSENTED = "application.voice_interview_consented"
    NO_SHOW = "application.voice_interview_no_show"
    TRANSCRIPT_OPENED = "application.voice_interview_opened"
    TRANSCRIPT_EXPORTED = "application.voice_transcript_exported"
    EVENT_REVIEWED = "application.integrity_event_reviewed"


class VoiceMessage:
    INVITED = "Interview invitation created. Share the link or the code."
    LINK_FETCHED = "Interview link checked successfully."
    INVITATIONS_FETCHED = "Interview invitation fetched successfully."
    REVOKED = "Interview invitation withdrawn."
    EMAIL_QUEUED = "The email is on its way."
    EMAIL_REPEATED = "This email was already sent a moment ago."
    OPENED = "Welcome."
    FETCHED = "Interview fetched successfully."
    CONSENT_SAVED = "Your agreement is saved."
    READY = "Your interview room is ready."
    EVENTS_SAVED = "Saved."
    ENDED = "Your interview has ended."
    SCAN_CHECKED = "Room check fetched successfully."
    TRANSCRIPT = "Transcript fetched successfully."
    EXPORTED = "Transcript export created."
    EVENTS = "Interview events fetched successfully."
    EVENT_REVIEWED = "Review saved."
    EVALUATION = "Evaluation fetched successfully."
    ERRORS = "Technical errors fetched successfully."

    CODE_NOT_VALID = (
        "We could not find this invitation. Check the code, or use the link you "
        "received."
    )
    EXPIRED = "This invitation has expired. Please contact the company."
    WITHDRAWN = "This invitation was withdrawn. Please contact the company."
    NO_INVITATION = "Open your interview link again."
    CONSENT_NEEDED = "Please read and accept the interview notice first."
    CONSENT_CHANGED = "The notice has changed. Please read it again."
    TOO_EARLY = "Your interview has not opened yet. Please come back at your time."
    NOT_OPEN = "This interview is not open. Please contact the company."
    FINISHED = "This interview is already finished."
    NOT_READY = (
        "Your interview is still being prepared. Please try again later, or contact the "
        "company."
    )
    RECORDING_UNAVAILABLE = (
        "Your interview cannot start right now because it cannot be recorded. Please try "
        "again in a few minutes. Nothing is lost."
    )
    STOPPED = (
        "This interview stopped because of a technical problem. The company will tell "
        "you what happens next. This is not counted against you."
    )
    TEXT_ONLY = "This interview is answered in writing. Open your personal page."
    TIME_NEEDED = "Offer an interview time for this candidate first."
    OWN_PROCTORING = (
        "The camera checks of this candidate are set in the interview round."
    )
    NOT_IN_INTERVIEW = "This candidate is not in the interview stage."
    CLOSED = "This application is closed."
    NO_ROUND = (
        "This person is not in a hiring process with an interview round. Add them to a "
        "campaign or a job with rounds first."
    )
    NO_STEP = "There is no AI interview in this campaign."
    RUNNING = "The interview is going on, so its invitation cannot change."
    NO_SKILLS = "Add at least one skill to the job first."
    PLAN_NOT_VALID = "The interview could not be prepared. Please contact the company."
    STARTED_IN_WRITING = (
        "You already started this interview on your personal page. Please finish it "
        "there."
    )
    UNKNOWN_SKILL = "Choose a skill of this job for each question."
    TOPIC_NEEDED = "Choose the topic of the group discussion for this candidate."
    TOPIC_NOT_FOUND = "This topic does not exist any more. Choose another one."
    DISCUSSION_TOO_LONG = (
        "The group discussion must leave at least 5 minutes for the interview."
    )
    AT_COMPANY = (
        "This interview takes place at the company. Please go there at your time. You "
        "do not need a code or a device."
    )
    TOO_MANY_INTERVIEWERS = (
        "An in-person interview can have at most 3 interviewers, one for each computer."
    )
    NO_DISCUSSION_IN_PERSON = (
        "A group discussion is not possible in person. Turn it off for this candidate."
    )
    NO_PROCTORING_IN_PERSON = "Camera checks are not possible in person."
    NOT_IN_PERSON = "This is an online interview. Use the link from the invitation."
    STATIONS_TOO_EARLY = (
        "The computers can be connected from 30 minutes before the interview."
    )
    CANDIDATE_CONSENT_NEEDED = (
        "The candidate has not accepted the interview notice yet."
    )
    NO_INVITATION_TO_SEND = "Create an invitation first."
    TIME_PASSED = "The time of this interview has passed."
    LINK_NOT_RECOVERABLE = (
        "The link of this invitation cannot be shown again. Create a new invitation."
    )
    NOT_ENDED = "The assessment starts when the interview has ended."


# Reasons why an in-person interview does not start, for the team
TEAM_START_PROBLEMS = {
    "too_early": "The interview can start from its start time.",
    "not_open": "The interview time is over, or the candidate is on hold.",
    "stopped": "The interview stopped. Let the candidate continue first.",
    "finished": "This interview is already finished.",
    "no_credits": "No interview credit is left.",
}
