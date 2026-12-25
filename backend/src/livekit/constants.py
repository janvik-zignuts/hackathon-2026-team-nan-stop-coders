from datetime import timedelta
from enum import StrEnum

# For all requests together. Shorter than the frontend's 15 seconds, so it gets our error
START_TIMEOUT_SECONDS = 12
# An agent that runs takes a call within a second or two. The page offers to try again
# after 25 seconds, so an unanswered call must count as over before that
CALL_MAX_AGE = timedelta(seconds=15)

# Only needed to join: LiveKit renews the token of a connected person by itself
TOKEN_LIFETIME = timedelta(minutes=10)

# The room waits as long as a token works. After that, joining would open an empty room
EMPTY_TIMEOUT_SECONDS = int(TOKEN_LIFETIME.total_seconds())
# Longer than the agent waits for a candidate to come back (REJOIN_TIMEOUT_S), so that a
# short loss of the connection never ends the room
DEPARTURE_TIMEOUT_SECONDS = 210
# Only needed to start watching
VIEWER_TOKEN_LIFETIME = timedelta(minutes=2)
# The candidate, the agent, the recorder, the proctor, and one spare place while someone
# reconnects. People who watch come on top. Unseen ones count too
MAX_PARTICIPANTS = 5
# In person: three computers, the agent, the recorder and three spare places
MAX_IN_PERSON_PARTICIPANTS = 8
# In person, the agent waits 10 minutes for a lost computer
IN_PERSON_DEPARTURE_TIMEOUT_SECONDS = 660
# Short, because a computer that the team removed could use its last token again
STATION_TOKEN_LIFETIME = timedelta(minutes=2)

# Error code of LiveKit when a limit of the plan is reached
TOO_MANY_REQUESTS = "resource_exhausted"
NOT_FOUND = "not_found"

MICROPHONE = "microphone"
CAMERA = "camera"
SCREEN_SHARE = "screen_share"
SCREEN_SHARE_AUDIO = "screen_share_audio"

# LiveKit signs each webhook with a short-lived token. An event older than this is refused
WEBHOOK_MAX_AGE = timedelta(minutes=10)


class EgressState(StrEnum):
    STARTING = "starting"
    ACTIVE = "active"
    ENDING = "ending"
    COMPLETE = "complete"
    FAILED = "failed"
    LIMIT_REACHED = "limit_reached"


class LiveKitMessage:
    NOT_CONFIGURED = "Voice calls are not configured on this server."
    UNAVAILABLE = "The voice call could not be started. Please try again."
    WEBHOOK_NOT_VALID = "The webhook signature is not valid."
