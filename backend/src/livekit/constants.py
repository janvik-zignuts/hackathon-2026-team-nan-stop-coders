from datetime import timedelta

# For all requests together. Shorter than the frontend's 15 seconds, so it gets our error
START_TIMEOUT_SECONDS = 12

# Only needed to join: LiveKit renews the token of a connected person by itself
TOKEN_LIFETIME = timedelta(minutes=10)

# The room waits as long as a token works. After that, joining would open an empty room
EMPTY_TIMEOUT_SECONDS = int(TOKEN_LIFETIME.total_seconds())
# Longer than the 60 seconds that the agent waits for a candidate to come back
DEPARTURE_TIMEOUT_SECONDS = 90
# The candidate, the agent, and one spare place while someone reconnects
MAX_PARTICIPANTS = 3

MICROPHONE = "microphone"


class LiveKitMessage:
    NOT_CONFIGURED = "Voice calls are not configured on this server."
    UNAVAILABLE = "The voice call could not be started. Please try again."
