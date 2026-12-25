from src.exceptions import ExternalServiceError


class AIError(ExternalServiceError):
    """The AI gave no usable answer."""
