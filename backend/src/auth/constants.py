from datetime import timedelta
from enum import StrEnum

ACCESS_COOKIE = "verviq_access"
# The frontend checks that this cookie exists before it opens a protected page
SESSION_COOKIE = "verviq_session"

MAX_FAILED_LOGINS = 5
LOCK_DURATION = timedelta(minutes=15)
# Two open tabs may refresh with the same token at almost the same time
REFRESH_REUSE_ALLOWANCE = timedelta(seconds=30)

RESET_LIFETIME = timedelta(minutes=30)
# At most one reset email per account in this time
RESET_INTERVAL = timedelta(minutes=1)
# The token follows a #, which browsers never send to a server, so it stays out of logs
RESET_LINK_PATH = "/reset-password#token="

PASSWORD_MIN_LENGTH = 8
# A limit, because hashing a very long password is slow
PASSWORD_MAX_LENGTH = 128


class LoginPortal(StrEnum):
    """The login page a person uses."""

    PLATFORM = "platform"
    ORGANISATION = "organisation"


class TokenType(StrEnum):
    ACCESS = "access"
    REFRESH = "refresh"


class OneTimeTokenKind(StrEnum):
    PASSWORD_RESET = "password_reset"


class AuditAction(StrEnum):
    LOGIN = "auth.login"
    PROFILE_UPDATED = "auth.profile_updated"
    PASSWORD_CHANGED = "auth.password_changed"
    PASSWORD_RESET = "auth.password_reset"
    PLATFORM_ADMIN_CREATED = "platform_admin.created"


class AuthMessage:
    LOGGED_IN = "Logged in successfully."
    REFRESHED = "Session refreshed."
    LOGGED_OUT = "Logged out successfully."
    LOGGED_OUT_ALL = "Logged out from all devices."
    PASSWORD_CHANGED = "Password changed. Other devices were logged out."
    RESET_REQUESTED = "If this email has an account, a reset link is on its way."
    PASSWORD_RESET = "Password changed. You can now log in."
    CURRENT_USER = "Current user fetched successfully."
    PROFILE_UPDATED = "Profile updated successfully."

    INVALID_CREDENTIALS = "Incorrect email or password."
    USE_ADMIN_LOGIN = "This account cannot log in on this page."
    USE_ORGANISATION_LOGIN = "Please use the organisation login page."
    WRONG_CURRENT_PASSWORD = "The current password is incorrect."
    ACCOUNT_LOCKED = "Too many wrong passwords. Please try again in 15 minutes."
    ACCOUNT_INACTIVE = "Your account is inactive. Please contact your administrator."
    NO_ORGANISATION = "Your account does not belong to an organisation."
    ORGANISATION_INACTIVE = "Your organisation is not active."
    SESSION_ENDED = "Your session has ended. Please log in again."
    ORIGIN_NOT_ALLOWED = "Requests from this address are not allowed."
    RESET_NOT_VALID = "This reset link is not valid any more. Please ask for a new one."
    PASSWORD_REUSED = "Choose a password that is different from your current one."
    EMAIL_IN_USE = "This email is already in use."
