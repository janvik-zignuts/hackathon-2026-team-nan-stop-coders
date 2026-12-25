from datetime import timedelta
from enum import StrEnum

# Every computer calls every 3 seconds, so it may miss two calls
CONNECTED_WITHIN = timedelta(seconds=10)
STATION_COOKIE = "interview_station"
# A day of interviews, with time to continue one that stopped
STATION_COOKIE_LIFETIME = timedelta(hours=24)
# For each network in an hour. All computers of an office share one address
OPEN_LIMIT = 60

# Closer results than this say nothing about which microphone is better
SAME_LEVEL_DB = 3
MIN_LEVEL_DB = -160
MAX_LEVEL_DB = 20


class StationState(StrEnum):
    SETUP = "setup"
    LIVE = "live"
    # A computer or the microphone is missing, so the interview and its time wait
    PAUSED = "paused"
    FINISHED = "finished"


# In `waiting_for`, next to the roles of missing computers
WAITING_FOR_MICROPHONE = "microphone"
WAITING_FOR_CONSENT = "consent"


class AuditAction(StrEnum):
    STARTED = "application.in_person_interview_started"
    DISCONNECTED = "application.interview_station_disconnected"


class StationMessage:
    FETCHED = "Computers fetched successfully."
    OPENED = "Choose the interviewer for this computer."
    CLAIMED = "This computer is connected."
    ALIVE = "Connected."
    CHECKED = "Sound check saved."
    CONSENT_SAVED = "The agreement is saved."
    READY = "The interview room is ready."
    MICROPHONE_CHOSEN = "Microphone chosen."
    MICROPHONE_MOVING = "The microphone moves as soon as nobody is speaking."
    DISCONNECTED = "Computer disconnected."
    COVERED = "Another computer speaks for this interviewer now."
    COVER_ENDED = "This interviewer speaks on its own computer again."
    STARTED = "The interview is starting."

    NO_STATION = "This computer is not connected any more. Type the code again."
    ROLE_TAKEN = "Another computer has this interviewer already."
    UNKNOWN_ROLE = "This interviewer is not part of the interview."
    STATION_MISSING = "The computer of this interviewer is not connected."
    COVER_NOT_POSSIBLE = (
        "Choose another connected computer that nobody else is speaking for."
    )
    STATIONS_MISSING = "Connect a computer for every interviewer first."
    MICROPHONE_NEEDED = "Choose the microphone first."
    NOT_MICROPHONE = "Only the computer with the microphone can do this."
    NOT_STARTED = "The interview has not started yet."
    FINISHED = "This interview is over."
