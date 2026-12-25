from datetime import timedelta
from enum import StrEnum

# Credits that end within this time are counted on the overview
ENDING_SOON = timedelta(days=7)


class UserStatus(StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"


class AuditAction(StrEnum):
    USER_ACTIVATED = "user.activated"
    USER_DEACTIVATED = "user.deactivated"
    USER_UPDATED = "user.updated"
    USER_RESET_SENT = "user.password_reset_sent"


class PlatformMessage:
    ORGANISATIONS_LISTED = "Organisations fetched successfully."
    ORGANISATION_FETCHED = "Organisation fetched successfully."
    ORGANISATION_INVITED = "Invite sent by email. You can also copy the link now."
    ORGANISATION_INVITED_NO_EMAIL = "Organisation invited, but the email was not sent. Copy the link now or renew it."
    UPDATED = "Organisation updated successfully."
    OWNER_UPDATED = "Owner updated successfully."
    REMOVED = "Organisation deleted. Everyone in it was logged out."
    ACTIVATED = "Organisation activated successfully."
    DEACTIVATED = "Organisation deactivated. Everyone in it was logged out."
    MODULES_UPDATED = "Modules updated successfully."
    OVERVIEW_FETCHED = "Overview fetched successfully."
    PLAN_GIVEN = "Plan given successfully."
    USERS_LISTED = "Users fetched successfully."
    USER_FETCHED = "User fetched successfully."
    USER_ACTIVATED = "User activated. They can log in again."
    USER_DEACTIVATED = "User deactivated. They were logged out everywhere."
    RESET_SENT = "Password reset link sent by email."
    EVENTS_LISTED = "Audit log fetched successfully."

    OWN_ACCOUNT = "You cannot deactivate your own account."
    ALREADY_ACTIVE = "This user is already active."
    ALREADY_INACTIVE = "This user is already inactive."
    RESET_NOT_SENT = (
        "The email was not sent. A link may have just been sent, so please try again "
        "in a minute."
    )
