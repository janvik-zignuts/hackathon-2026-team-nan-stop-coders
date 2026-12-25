from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, status

from src.auth.dependencies import DbSession, Owner, require_permission
from src.auth.service import AuthContext
from src.billing.constants import BillingMessage
from src.billing.schemas import CheckoutRequest
from src.exceptions import raise_api_error
from src.organisations import service
from src.organisations.constants import (
    InviteStatus,
    MembershipStatus,
    OrganisationMessage,
    RegistrationStep,
)
from src.organisations.schemas import (
    AccessOptions,
    InviteAcceptRequest,
    InviteCreate,
    InviteLink,
    InvitePreview,
    InvitePreviewRequest,
    InviteRead,
    MemberModulesUpdate,
    MemberRead,
    MemberRolesUpdate,
    MemberUpdate,
    OrganisationRead,
    OrganisationRegistered,
    OrganisationUpdate,
    RegisterRequest,
    RoleCreate,
    RolePermissionsUpdate,
    RoleRead,
    RoleUpdate,
    TransferOwnershipRequest,
)
from src.pagination import PaginatedData, PaginationParams, pagination_params
from src.schemas import ApiResponse, EmptyData, IdStr, error_responses, success

joining_router = APIRouter(tags=["joining"])
team_router = APIRouter(prefix="/team", tags=["team"])
organisation_router = APIRouter(prefix="/organisation", tags=["organisation"])

CanRead = Annotated[AuthContext, Depends(require_permission("team.read"))]
CanUpdate = Annotated[AuthContext, Depends(require_permission("team.update"))]
CanInvite = Annotated[AuthContext, Depends(require_permission("team.invite"))]
CanManageRoles = Annotated[
    AuthContext, Depends(require_permission("team.manage_roles"))
]
CanReadSettings = Annotated[AuthContext, Depends(require_permission("settings.read"))]
CanUpdateSettings = Annotated[
    AuthContext, Depends(require_permission("settings.update"))
]
MemberId = Annotated[
    IdStr, Path(description="Membership ID: `id` in the member list, not `user_id`")
]
InviteId = Annotated[IdStr, Path(description="Invite ID from the invite list")]
RoleId = Annotated[IdStr, Path(description="Role ID from the role list")]
Page = Annotated[PaginationParams, Depends(pagination_params)]
Search = Annotated[
    str | None, Query(max_length=200, description="Part of a name or email")
]

NOT_LOGGED_IN = "Not logged in, or the session has ended"
NO_PERMISSION = (
    "No permission, the account or organisation is not active, or the change would give "
    "access that you do not have"
)
WRONG_ORIGIN = "The request did not come from the frontend"
NOT_FOUND = "Not found in your organisation"
INVALID = "Validation failed"
OWNER = "The owner cannot be changed here"
BAD_INVITE = "The link is not valid, or was used, renewed or cancelled"
OLD_INVITE = "The link has expired"


@joining_router.post(
    "/organisations/register",
    status_code=status.HTTP_201_CREATED,
    operation_id="register_organisation",
    summary="Register a company",
    description=(
        "Public. Creates the organisation as `invited`, with every module on. No "
        "approval is needed. Free plan: open `set_password_link` next, which creates the "
        "login and makes the organisation active. Paid plan: open `checkout_link` next; "
        "the link to set a password is emailed when the payment is confirmed. "
        "Registering again before the password is set replaces the first registration, "
        "unless a payment was made or reported."
    ),
    responses=error_responses(
        {
            400: BillingMessage.PLAN_NOT_AVAILABLE,
            403: WRONG_ORIGIN,
            409: "The admin email belongs to an organisation, Verviq invited it, or it "
            "already paid",
            422: INVALID,
            503: "The seed script has not run",
        }
    ),
)
async def register_organisation(
    data: RegisterRequest, session: DbSession
) -> ApiResponse[OrganisationRegistered]:
    try:
        registered = await service.register(session, data)
        message = (
            OrganisationMessage.REGISTERED_PAY
            if registered.next_step == RegistrationStep.PAY
            else OrganisationMessage.REGISTERED
        )
        return success(message, registered, status.HTTP_201_CREATED)
    except Exception as exc:
        raise_api_error(exc)


@joining_router.post(
    "/checkout/switch-to-free",
    operation_id="switch_checkout_to_free",
    summary="Use the Free plan instead of paying, before the first login",
    description=(
        "Public: the token of the payment link is the only credential. Cancels the "
        "unpaid order. Open `set_password_link` next; it is also emailed."
    ),
    responses=error_responses(
        {
            403: WRONG_ORIGIN,
            404: BillingMessage.CHECKOUT_NOT_VALID,
            409: "The order is paid, cancelled, or its payment is being checked",
            422: INVALID,
        }
    ),
)
async def switch_checkout_to_free(
    data: CheckoutRequest, session: DbSession
) -> ApiResponse[OrganisationRegistered]:
    try:
        registered = await service.switch_registration_to_free(
            session, data.token.get_secret_value()
        )
        return success(OrganisationMessage.SWITCHED_TO_FREE, registered)
    except Exception as exc:
        raise_api_error(exc)


@joining_router.post(
    "/invites/preview",
    operation_id="preview_invite",
    summary="Read an invite before accepting it",
    description=(
        "Public: the token is the only credential. It goes in the body so that it stays"
        " out of server logs. Does not use up the invite."
    ),
    responses=error_responses(
        {
            403: "The organisation is not active, or wrong origin",
            404: BAD_INVITE,
            410: OLD_INVITE,
            422: INVALID,
        }
    ),
)
async def preview_invite(
    data: InvitePreviewRequest, session: DbSession
) -> ApiResponse[InvitePreview]:
    try:
        preview = await service.preview_invite(session, data.token.get_secret_value())
        return success(OrganisationMessage.INVITE_VALID, preview)
    except Exception as exc:
        raise_api_error(exc)


@joining_router.post(
    "/invites/accept",
    operation_id="accept_invite",
    summary="Accept an invite",
    description=(
        "Public. Works once. A new person sends a new password, and a name when the "
        "preview has none; a person "
        "with an account confirms the existing password. Role and module choices apply "
        "together. An invited owner also makes the organisation active, and its credits "
        "start. Does not log in: call `POST /auth/login` next."
    ),
    responses=error_responses(
        {
            400: "The name is missing, or the existing password is wrong",
            403: "The account or organisation is not active, or wrong origin",
            404: BAD_INVITE,
            409: "The email already belongs to an organisation",
            410: OLD_INVITE,
            422: INVALID,
            423: "Locked after too many wrong passwords",
        }
    ),
)
async def accept_invite(
    data: InviteAcceptRequest, session: DbSession
) -> ApiResponse[EmptyData]:
    try:
        await service.accept_invite(session, data)
        return success(OrganisationMessage.INVITE_ACCEPTED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)


@team_router.get(
    "/members",
    operation_id="list_members",
    summary="List members",
    description="Requires the `team.read` permission. Sorted by name.",
    responses=error_responses({401: NOT_LOGGED_IN, 403: NO_PERMISSION, 422: INVALID}),
)
async def list_members(
    context: CanRead,
    session: DbSession,
    page: Page,
    search: Search = None,
    member_status: Annotated[
        MembershipStatus | None,
        Query(alias="status", description="Only members with this status"),
    ] = None,
) -> ApiResponse[PaginatedData[MemberRead]]:
    try:
        items, total = await service.list_members(
            session,
            context.organisation_id,
            page=page,
            search=search,
            status=member_status,
        )
        data = PaginatedData[MemberRead](
            items=items, total=total, page=page.page, page_size=page.page_size
        )
        return success(OrganisationMessage.MEMBERS_LISTED, data)
    except Exception as exc:
        raise_api_error(exc)


@team_router.patch(
    "/members/{member_id}",
    operation_id="update_member",
    summary="Deactivate or reactivate a member",
    description=(
        "Requires the `team.update` permission. Deactivating logs the person out at "
        "once. Refused if the member has more access than you."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: OWNER,
            422: INVALID,
        }
    ),
)
async def update_member(
    member_id: MemberId, data: MemberUpdate, context: CanUpdate, session: DbSession
) -> ApiResponse[MemberRead]:
    try:
        member = await service.update_member_status(
            session, context, member_id, data.status
        )
        return success(OrganisationMessage.MEMBER_UPDATED, member)
    except Exception as exc:
        raise_api_error(exc)


@team_router.delete(
    "/members/{member_id}",
    operation_id="remove_member",
    summary="Remove a member",
    description=(
        "Requires the `team.update` permission. Logs the person out at once. Their "
        "account stays, so they can be invited again. Refused if the member has more "
        "access than you."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: OWNER,
            422: INVALID,
        }
    ),
)
async def remove_member(
    member_id: MemberId, context: CanUpdate, session: DbSession
) -> ApiResponse[EmptyData]:
    try:
        await service.remove_member(session, context, member_id)
        return success(OrganisationMessage.MEMBER_REMOVED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)


@team_router.put(
    "/members/{member_id}/modules",
    operation_id="set_member_modules",
    summary="Switch modules off or on for a member",
    description=(
        "Requires the `team.update` permission. Can only take away access that the "
        "roles give, or give it back. Refused if the member has more access than you."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            400: "Unknown module",
            409: OWNER,
            422: INVALID,
        }
    ),
)
async def set_member_modules(
    member_id: MemberId,
    data: MemberModulesUpdate,
    context: CanUpdate,
    session: DbSession,
) -> ApiResponse[MemberRead]:
    try:
        member = await service.set_member_modules(
            session, context, member_id, data.disabled_modules
        )
        return success(OrganisationMessage.MEMBER_UPDATED, member)
    except Exception as exc:
        raise_api_error(exc)


@team_router.put(
    "/members/{member_id}/roles",
    operation_id="set_member_roles",
    summary="Change a member's roles",
    description=(
        "Requires the `team.manage_roles` permission. Replaces the full list. You "
        "cannot give access that you do not have, or change a member who has more "
        "access than you."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            400: "Unknown role",
            409: OWNER,
            422: INVALID,
        }
    ),
)
async def set_member_roles(
    member_id: MemberId,
    data: MemberRolesUpdate,
    context: CanManageRoles,
    session: DbSession,
) -> ApiResponse[MemberRead]:
    try:
        member = await service.set_member_roles(
            session, context, member_id, data.role_ids
        )
        return success(OrganisationMessage.MEMBER_UPDATED, member)
    except Exception as exc:
        raise_api_error(exc)


@team_router.get(
    "/invites",
    operation_id="list_invites",
    summary="List invites",
    description=(
        "Requires the `team.read` permission. Newest first. The link itself is never "
        "returned here."
    ),
    responses=error_responses({401: NOT_LOGGED_IN, 403: NO_PERMISSION, 422: INVALID}),
)
async def list_invites(
    context: CanRead,
    session: DbSession,
    page: Page,
    invite_status: Annotated[
        InviteStatus | None,
        Query(alias="status", description="Only invites with this status"),
    ] = None,
) -> ApiResponse[PaginatedData[InviteRead]]:
    try:
        items, total = await service.list_invites(
            session, context, status=invite_status, page=page
        )
        data = PaginatedData[InviteRead](
            items=items, total=total, page=page.page, page_size=page.page_size
        )
        return success(OrganisationMessage.INVITES_LISTED, data)
    except Exception as exc:
        raise_api_error(exc)


@team_router.post(
    "/invites",
    status_code=status.HTTP_201_CREATED,
    operation_id="create_invite",
    summary="Invite a person",
    description=(
        "Requires the `team.invite` permission. Emails a link that works once and lasts"
        " 7 days, and returns it once. If `email_sent` is false the invite is still "
        "valid: copy the link or renew it. You cannot give access that you do not have."
    ),
    responses=error_responses(
        {
            400: "Unknown role or module",
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            409: "The email belongs to an organisation or already has an open invite",
            422: INVALID,
        }
    ),
)
async def create_invite(
    data: InviteCreate, context: CanInvite, session: DbSession
) -> ApiResponse[InviteLink]:
    try:
        link = await service.create_invite(session, context, data)
        message = (
            OrganisationMessage.INVITE_CREATED
            if link.email_sent
            else OrganisationMessage.INVITE_CREATED_NO_EMAIL
        )
        return success(message, link, status.HTTP_201_CREATED)
    except Exception as exc:
        raise_api_error(exc)


@team_router.post(
    "/invites/{invite_id}/renew",
    operation_id="renew_invite",
    summary="Get a new invite link",
    description=(
        "Requires the `team.invite` permission. For a lost or expired link. Emails and "
        "returns a new link; the old link stops working."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: "The invite was accepted or cancelled",
            422: INVALID,
        }
    ),
)
async def renew_invite(
    invite_id: InviteId, context: CanInvite, session: DbSession
) -> ApiResponse[InviteLink]:
    try:
        link = await service.renew_invite(session, context, invite_id)
        message = (
            OrganisationMessage.INVITE_RENEWED
            if link.email_sent
            else OrganisationMessage.INVITE_RENEWED_NO_EMAIL
        )
        return success(message, link)
    except Exception as exc:
        raise_api_error(exc)


@team_router.delete(
    "/invites/{invite_id}",
    operation_id="cancel_invite",
    summary="Cancel an invite",
    description=(
        "Requires the `team.invite` permission. The link stops working at once."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: "The invite was accepted or cancelled",
            422: INVALID,
        }
    ),
)
async def cancel_invite(
    invite_id: InviteId, context: CanInvite, session: DbSession
) -> ApiResponse[EmptyData]:
    try:
        await service.cancel_invite(session, context, invite_id)
        return success(OrganisationMessage.INVITE_CANCELLED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)


@team_router.get(
    "/roles",
    operation_id="list_roles",
    summary="List roles",
    description=(
        "Requires the `team.read` permission. Starter roles first, then by name."
    ),
    responses=error_responses({401: NOT_LOGGED_IN, 403: NO_PERMISSION, 422: INVALID}),
)
async def list_roles(
    context: CanRead, session: DbSession, page: Page
) -> ApiResponse[PaginatedData[RoleRead]]:
    try:
        items, total = await service.list_roles(session, context, page=page)
        data = PaginatedData[RoleRead](
            items=items, total=total, page=page.page, page_size=page.page_size
        )
        return success(OrganisationMessage.ROLES_LISTED, data)
    except Exception as exc:
        raise_api_error(exc)


@team_router.get(
    "/access-options",
    operation_id="get_access_options",
    summary="List modules and actions for roles and invites",
    description=(
        "Requires the `team.read` permission. Only modules that are on for the "
        "organisation. `can_give` shows what you may give to others."
    ),
    responses=error_responses({401: NOT_LOGGED_IN, 403: NO_PERMISSION}),
)
async def get_access_options(
    context: CanRead, session: DbSession
) -> ApiResponse[AccessOptions]:
    try:
        options = await service.get_access_options(session, context)
        return success(OrganisationMessage.ACCESS_OPTIONS_LISTED, options)
    except Exception as exc:
        raise_api_error(exc)


@team_router.post(
    "/roles",
    status_code=status.HTTP_201_CREATED,
    operation_id="create_role",
    summary="Create a custom role",
    description=(
        "Requires the `team.manage_roles` permission. You can use only permissions that"
        " you have."
    ),
    responses=error_responses(
        {
            400: "Unknown permission",
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            409: "The name is already in use",
            422: INVALID,
        }
    ),
)
async def create_role(
    data: RoleCreate, context: CanManageRoles, session: DbSession
) -> ApiResponse[RoleRead]:
    try:
        role = await service.create_role(session, context, data)
        return success(OrganisationMessage.ROLE_CREATED, role, status.HTTP_201_CREATED)
    except Exception as exc:
        raise_api_error(exc)


@team_router.patch(
    "/roles/{role_id}",
    operation_id="update_role",
    summary="Rename or describe a custom role",
    description="Requires the `team.manage_roles` permission.",
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: "A starter role, or the name is already in use",
            422: INVALID,
        }
    ),
)
async def update_role(
    role_id: RoleId, data: RoleUpdate, context: CanManageRoles, session: DbSession
) -> ApiResponse[RoleRead]:
    try:
        role = await service.update_role(session, context, role_id, data)
        return success(OrganisationMessage.ROLE_UPDATED, role)
    except Exception as exc:
        raise_api_error(exc)


@team_router.put(
    "/roles/{role_id}/permissions",
    operation_id="set_role_permissions",
    summary="Change what a custom role allows",
    description=(
        "Requires the `team.manage_roles` permission. Replaces the full list. You can "
        "add only permissions that you have. Members with this role are affected on "
        "their next request."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            400: "Unknown permission",
            409: "A starter role",
            422: INVALID,
        }
    ),
)
async def set_role_permissions(
    role_id: RoleId,
    data: RolePermissionsUpdate,
    context: CanManageRoles,
    session: DbSession,
) -> ApiResponse[RoleRead]:
    try:
        role = await service.set_role_permissions(
            session, context, role_id, data.permissions
        )
        return success(OrganisationMessage.ROLE_UPDATED, role)
    except Exception as exc:
        raise_api_error(exc)


@team_router.delete(
    "/roles/{role_id}",
    operation_id="delete_role",
    summary="Delete a custom role",
    description="Requires the `team.manage_roles` permission.",
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: "A starter role, or the role is used by a member or an open invite",
            422: INVALID,
        }
    ),
)
async def delete_role(
    role_id: RoleId, context: CanManageRoles, session: DbSession
) -> ApiResponse[EmptyData]:
    try:
        await service.delete_role(session, context, role_id)
        return success(OrganisationMessage.ROLE_DELETED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)


@organisation_router.get(
    "",
    operation_id="get_my_organisation",
    summary="Get my organisation",
    description="Requires the `settings.read` permission.",
    responses=error_responses({401: NOT_LOGGED_IN, 403: NO_PERMISSION}),
)
async def get_my_organisation(
    context: CanReadSettings, session: DbSession
) -> ApiResponse[OrganisationRead]:
    try:
        organisation = await service.get_organisation(session, context)
        return success(OrganisationMessage.ORGANISATION_FETCHED, organisation)
    except Exception as exc:
        raise_api_error(exc)


@organisation_router.patch(
    "",
    operation_id="update_my_organisation",
    summary="Update my organisation",
    description=(
        "Requires the `settings.update` permission. Send only the fields to change."
    ),
    responses=error_responses({401: NOT_LOGGED_IN, 403: NO_PERMISSION, 422: INVALID}),
)
async def update_my_organisation(
    data: OrganisationUpdate, context: CanUpdateSettings, session: DbSession
) -> ApiResponse[OrganisationRead]:
    try:
        organisation = await service.update_organisation(session, context, data)
        return success(OrganisationMessage.ORGANISATION_UPDATED, organisation)
    except Exception as exc:
        raise_api_error(exc)


@organisation_router.post(
    "/transfer-ownership",
    operation_id="transfer_my_ownership",
    summary="Transfer ownership",
    description=(
        "Owner only. The new owner must be an active member. They become an "
        "organisation admin with every module. The old owner stays an organisation "
        "admin."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: "Not the owner, or wrong origin",
            404: NOT_FOUND,
            409: "The new owner is not another active member",
            422: INVALID,
        }
    ),
)
async def transfer_my_ownership(
    data: TransferOwnershipRequest, context: Owner, session: DbSession
) -> ApiResponse[EmptyData]:
    try:
        await service.transfer_ownership(
            session,
            context.organisation_id,
            data.member_id,
            actor=context.user,
            current_owner_id=context.membership_id,
        )
        return success(OrganisationMessage.OWNERSHIP_TRANSFERRED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)


router = APIRouter()
router.include_router(joining_router)
router.include_router(team_router)
router.include_router(organisation_router)
