from src.exceptions import AppError


class PlanNotPossibleError(AppError):
    """There is nothing to ask, or the plan breaks the live contract."""

    status_code = 409
    message = "The interview could not be prepared. Please contact the company."
