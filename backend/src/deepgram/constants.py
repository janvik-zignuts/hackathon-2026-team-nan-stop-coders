API_URL = "https://api.deepgram.com/v1"
# A whole interview is analysed in one request
TIMEOUT_SECONDS = 240


class DeepgramErrorCode:
    NOT_CONFIGURED = "speaker_analysis_not_configured"
    REFUSED = "speaker_analysis_refused"
    FAILED = "speaker_analysis_failed"
