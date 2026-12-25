from datetime import timedelta
from enum import StrEnum

SLUG_MAX_LENGTH = 200
INVITE_LIFETIME = timedelta(days=7)
# The token follows a #, which browsers never send to a server, so it stays out of logs
INVITE_LINK_PATH = "/join#token="


class OrganisationStatus(StrEnum):
    # The owner has not set a password yet
    INVITED = "invited"
    ACTIVE = "active"
    INACTIVE = "inactive"


class JoinMethod(StrEnum):
    REQUEST = "request"
    PLATFORM_INVITE = "platform_invite"


class RegistrationStep(StrEnum):
    """What a company does next after it registers."""

    SET_PASSWORD = "set_password"
    PAY = "pay"


class MembershipStatus(StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"


class InviteStatus(StrEnum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    CANCELLED = "cancelled"
    # Never saved: a pending invite whose time has passed is shown as expired
    EXPIRED = "expired"


class RoleCode(StrEnum):
    ORGANISATION_ADMIN = "organisation_admin"
    RECRUITER = "recruiter"
    INTERVIEWER = "interviewer"
    VIEWER = "viewer"


# The organisation admin gets every permission, so only the other roles need a list
RECRUITER_PERMISSIONS = frozenset(
    {
        "dashboard.read",
        "campaigns.read",
        "campaigns.create",
        "campaigns.update",
        "campaigns.delete",
        "candidates.read",
        "candidates.create",
        "candidates.update",
        "candidates.delete",
        "candidates.invite",
        "candidates.review",
        "templates.read",
        "templates.create",
        "templates.update",
        "templates.delete",
        "templates.approve",
        "interviews.read",
        "practicals.read",
        "group_discussions.read",
        "group_discussions.create",
        "group_discussions.manage",
        "reports.read",
        "reports.create",
        "reports.decide",
        "settings.read",
    }
)
# `candidates.review` opens only the campaigns the person is assigned to
INTERVIEWER_PERMISSIONS = frozenset({"dashboard.read", "candidates.review"})
# Campaigns and their counts, without any candidate
VIEWER_PERMISSIONS = frozenset({"dashboard.read", "campaigns.read"})

# (code, name, description, permissions) for the roles below the organisation admin
STARTER_ROLES = (
    (
        RoleCode.RECRUITER,
        "Recruiter",
        "Runs hiring and can view settings, without access to the team",
        RECRUITER_PERMISSIONS,
    ),
    (
        RoleCode.INTERVIEWER,
        "Interviewer",
        "Rates the candidates of assigned campaigns",
        INTERVIEWER_PERMISSIONS,
    ),
    (
        RoleCode.VIEWER,
        "Viewer",
        "Sees campaigns and progress, without candidate details",
        VIEWER_PERMISSIONS,
    ),
)


class AuditAction(StrEnum):
    ORGANISATION_REGISTERED = "organisation.registered"
    ORGANISATION_REMOVED = "organisation.removed"
    ORGANISATION_INVITED = "organisation.invited"
    ORGANISATION_STATUS_CHANGED = "organisation.status_changed"
    ORGANISATION_MODULES_CHANGED = "organisation.modules_changed"
    ORGANISATION_UPDATED = "organisation.updated"
    OWNERSHIP_TRANSFERRED = "organisation.ownership_transferred"
    INVITE_CREATED = "invite.created"
    INVITE_RENEWED = "invite.renewed"
    INVITE_CANCELLED = "invite.cancelled"
    INVITE_ACCEPTED = "invite.accepted"
    MEMBER_STATUS_CHANGED = "member.status_changed"
    MEMBER_REMOVED = "member.removed"
    MEMBER_ROLES_CHANGED = "member.roles_changed"
    MEMBER_MODULES_CHANGED = "member.modules_changed"
    ROLE_CREATED = "role.created"
    ROLE_UPDATED = "role.updated"
    ROLE_DELETED = "role.deleted"
    ROLE_PERMISSIONS_CHANGED = "role.permissions_changed"


class OrganisationMessage:
    REGISTERED = "Your organisation is registered. Set your password to continue."
    REGISTERED_PAY = "Your organisation is registered. Please pay to continue."
    SWITCHED_TO_FREE = "You are on the Free plan. Set your password to continue."
    INVITE_VALID = "This invite is valid."
    INVITE_ACCEPTED = "Invite accepted. You can now log in."
    MEMBERS_LISTED = "Members fetched successfully."
    MEMBER_UPDATED = "Member updated successfully."
    MEMBER_REMOVED = "Member removed successfully."
    INVITES_LISTED = "Invites fetched successfully."
    INVITE_CREATED = "Invite sent by email. You can also copy the link now."
    INVITE_CREATED_NO_EMAIL = (
        "Invite created, but the email was not sent. Copy the link now or renew it."
    )
    INVITE_RENEWED = "New link sent by email. The old link no longer works."
    INVITE_RENEWED_NO_EMAIL = (
        "New link created, but the email was not sent. Copy the link now or renew it."
    )
    INVITE_CANCELLED = "Invite cancelled successfully."
    ROLES_LISTED = "Roles fetched successfully."
    ACCESS_OPTIONS_LISTED = "Access options fetched successfully."
    ROLE_CREATED = "Role created successfully."
    ROLE_UPDATED = "Role updated successfully."
    ROLE_DELETED = "Role deleted successfully."
    ORGANISATION_FETCHED = "Organisation fetched successfully."
    ORGANISATION_UPDATED = "Organisation updated successfully."
    OWNERSHIP_TRANSFERRED = "Ownership transferred successfully."

    NOT_SET_UP = (
        "Verviq is not ready for new organisations yet. Please try again later."
    )
    TRY_AGAIN = "Another change was made at the same time. Please try again."
    INVITE_NOT_VALID = "This invite link is not valid or was already used."
    INVITE_EXPIRED = "This invite link has expired. Please ask for a new one."
    INVITE_NOT_PENDING = "Only an invite that was not accepted or cancelled can change."
    ALREADY_IN_ORGANISATION = "This email already belongs to an organisation."
    ALREADY_INVITED = "This email already has an invite. Renew it to get a new link."
    OWNER_ALREADY_INVITED = (
        "Verviq already invited this email. Please use the link in that email."
    )
    REGISTRATION_PAID = (
        "You have already registered and paid. Please use the link we emailed you, or "
        "contact Verviq."
    )
    NAME_REQUIRED = "Please enter your name."
    WRONG_PASSWORD = "This email already has an account. Enter its existing password."
    OWNER_PROTECTED = "Only Verviq can change the owner's access."
    MEMBER_HAS_MORE_ACCESS = "You cannot change a member who has more access than you."
    ACCESS_NOT_HELD = "You cannot give access that you do not have."
    UNKNOWN_MODULE = "One or more modules do not exist."
    UNKNOWN_PERMISSION = "One or more permissions do not exist."
    UNKNOWN_ROLE = "One or more roles do not exist."
    ROLE_NAME_IN_USE = "A role with this name already exists."
    ROLE_IN_USE = "This role is used by a member or an open invite."
    OWN_ACCESS = "You cannot change your own access. Ask the owner or another admin."
    OWN_ROLE = "You have this role, so you cannot change what it allows."
    ROLE_HAS_MORE_ACCESS = "You cannot change a role that allows more than you have."
    STATUS_CHANGE_NOT_ALLOWED = "This is not possible in the organisation's status."
    NEW_OWNER_NOT_ALLOWED = "The new owner must be another active member."
