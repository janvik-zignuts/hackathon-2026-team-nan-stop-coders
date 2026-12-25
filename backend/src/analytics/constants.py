MAX_RECENT_INTERVIEWS = 5
MAX_DASHBOARD_ACTIONS = 5

# Lowest and highest score of each bar of the score chart
SCORE_RANGES = ((0, 19), (20, 39), (40, 59), (60, 79), (80, 100))


class AnalyticsMessage:
    DASHBOARD_FETCHED = "Dashboard fetched successfully."
    CAMPAIGN_FETCHED = "Campaign analytics fetched successfully."

    DATE_ORDER = "The start date must not be after the end date."
