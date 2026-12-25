from src.exceptions import ExternalServiceError


class DeepgramError(ExternalServiceError):
    """Deepgram could not analyse a recording."""
