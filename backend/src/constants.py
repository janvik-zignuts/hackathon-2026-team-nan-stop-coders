class ResponseMessage:
    HEALTH_OK = "Service is healthy."
    NOT_FOUND = "The requested resource was not found."
    VALIDATION_FAILED = "Validation failed."
    UNAUTHORIZED = "Authentication is required."
    FORBIDDEN = "You do not have permission to perform this action."
    INTERNAL_ERROR = "Something went wrong. Please try again later."
    SERVICE_UNAVAILABLE = (
        "This service is not available right now. Please try again later."
    )
