from src.analytics.constants import AnalyticsMessage
from src.exceptions import AppError


class DateOrderError(AppError):
    message = AnalyticsMessage.DATE_ORDER
