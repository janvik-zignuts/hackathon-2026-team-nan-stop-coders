from src.exceptions import ExternalServiceError


class E2BError(ExternalServiceError):
    """The code could not be run. It says nothing about the code itself."""
