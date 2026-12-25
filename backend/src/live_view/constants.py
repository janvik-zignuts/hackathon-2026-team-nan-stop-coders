from datetime import timedelta
from enum import StrEnum

# The page confirms this often. Without it for longer than the limit, the viewing ends
CONFIRM_SECONDS = 15
SILENCE_LIMIT = timedelta(seconds=45)
# From this version on, the notice says that people may watch
MIN_CONSENT_VERSION = 3
SWEEP_BATCH = 100


class EndReason(StrEnum):
    LEFT = "left"
    TIMED_OUT = "timed_out"
    INTERVIEW_ENDED = "interview_ended"
    NO_PERMISSION = "no_permission"
    # The same person opened it again
    REPLACED = "replaced"


class AuditAction(StrEnum):
    STARTED = "application.live_view_started"
    ENDED = "application.live_view_ended"


class LiveViewMessage:
    LISTED = "Live interviews fetched successfully."
    STARTED = "You are watching. The candidate cannot see or hear you."
    CONFIRMED = "Viewing confirmed."
    ENDED = "Viewing ended."
    VIEWINGS = "Viewings fetched successfully."

    TURNED_OFF = "Watching live interviews is turned off on this server."
    NOT_LIVE = "This interview is not live."
    NOT_AGREED = "The candidate agreed to a notice that does not mention live viewing."
    VIEWER_LIMIT = "{name} is watching this interview already."
    VIEWING_ENDED = "This viewing has ended."
