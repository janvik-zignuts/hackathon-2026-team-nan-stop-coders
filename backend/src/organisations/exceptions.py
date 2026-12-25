from fastapi import status

from src.exceptions import AppError, NotFoundError, PermissionDeniedError
from src.organisations.constants import OrganisationMessage


class ConflictError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = OrganisationMessage.TRY_AGAIN


class NotSetUpError(AppError):
    """The seed script has not run, so there are no permissions to give."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    message = OrganisationMessage.NOT_SET_UP


class InviteNotValidError(NotFoundError):
    message = OrganisationMessage.INVITE_NOT_VALID


class InviteExpiredError(AppError):
    status_code = status.HTTP_410_GONE
    message = OrganisationMessage.INVITE_EXPIRED


class InviteNotPendingError(ConflictError):
    message = OrganisationMessage.INVITE_NOT_PENDING


class AlreadyInOrganisationError(ConflictError):
    message = OrganisationMessage.ALREADY_IN_ORGANISATION


class AlreadyInvitedError(ConflictError):
    message = OrganisationMessage.ALREADY_INVITED


class OwnerAlreadyInvitedError(ConflictError):
    message = OrganisationMessage.OWNER_ALREADY_INVITED


class RegistrationPaidError(ConflictError):
    message = OrganisationMessage.REGISTRATION_PAID


class NameRequiredError(AppError):
    message = OrganisationMessage.NAME_REQUIRED


class WrongPasswordError(AppError):
    message = OrganisationMessage.WRONG_PASSWORD


class OwnerProtectedError(ConflictError):
    message = OrganisationMessage.OWNER_PROTECTED


class MemberHasMoreAccessError(PermissionDeniedError):
    message = OrganisationMessage.MEMBER_HAS_MORE_ACCESS


class AccessNotHeldError(PermissionDeniedError):
    message = OrganisationMessage.ACCESS_NOT_HELD


class UnknownModuleError(AppError):
    message = OrganisationMessage.UNKNOWN_MODULE


class UnknownPermissionError(AppError):
    message = OrganisationMessage.UNKNOWN_PERMISSION


class UnknownRoleError(AppError):
    message = OrganisationMessage.UNKNOWN_ROLE


class RoleNameInUseError(ConflictError):
    message = OrganisationMessage.ROLE_NAME_IN_USE


class RoleInUseError(ConflictError):
    message = OrganisationMessage.ROLE_IN_USE


class OwnAccessError(PermissionDeniedError):
    message = OrganisationMessage.OWN_ACCESS


class OwnRoleError(PermissionDeniedError):
    message = OrganisationMessage.OWN_ROLE


class RoleHasMoreAccessError(PermissionDeniedError):
    message = OrganisationMessage.ROLE_HAS_MORE_ACCESS


class StatusChangeError(ConflictError):
    message = OrganisationMessage.STATUS_CHANGE_NOT_ALLOWED


class NewOwnerError(ConflictError):
    message = OrganisationMessage.NEW_OWNER_NOT_ALLOWED
