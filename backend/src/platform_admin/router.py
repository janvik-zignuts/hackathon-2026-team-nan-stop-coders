from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, status

from src.auth.dependencies import DbSession, PlatformAdmin
from src.billing.constants import BillingMessage
from src.billing.schemas import PaymentCreate, PlanGrant
from src.exceptions import raise_api_error
from src.organisations.constants import OrganisationMessage, OrganisationStatus
from src.organisations.schemas import (
    InviteLink,
    OrganisationDetailsUpdate,
    TransferOwnershipRequest,
)
from src.pagination import PaginatedData, PaginationParams, pagination_params
from src.platform_admin import service
from src.platform_admin.constants import PlatformMessage, UserStatus
from src.platform_admin.schemas import (
    AuditEventRead,
    DeactivateRequest,
    ModulesUpdate,
    OrganisationDetail,
    OrganisationInvite,
    OrganisationInvited,
    OrganisationListItem,
    OwnerUpdate,
    PaymentRecorded,
    PlanGiven,
    PlatformOverview,
    UserDetail,
    UserItem,
)
from src.schemas import ApiResponse, EmptyData, IdStr, error_responses, success

router = APIRouter(prefix="/platform", tags=["platform"])

NOT_LOGGED_IN = "Not logged in, or the session has ended"
NOT_ADMIN = "Not a platform admin, or the request did not come from the frontend"
NOT_FOUND = "Not found"
WRONG_STATUS = "Not possible in the current status"
UNKNOWN_MODULE = "Unknown module"
INVALID = "Validation failed"


OrganisationId = Annotated[
    IdStr, Path(description="Organisation ID from the organisation list")
]
UserId = Annotated[IdStr, Path(description="Account ID from the user list")]
Page = Annotated[PaginationParams, Depends(pagination_params)]


@router.get(
    "/organisations",
    operation_id="list_organisations",
    summary="List organisations",
    description="Platform admin only. Newest first.",
    responses=error_responses({401: NOT_LOGGED_IN, 403: NOT_ADMIN, 422: INVALID}),
)
async def list_organisations(
    _: PlatformAdmin,
    session: DbSession,
    page: Annotated[PaginationParams, Depends(pagination_params)],
    organisation_status: Annotated[
        OrganisationStatus | None,
        Query(alias="status", description="Only organisations with this status"),
    ] = None,
    search: Annotated[
        str | None,
        Query(
            max_length=200, description="Part of an organisation name or owner email"
        ),
    ] = None,
) -> ApiResponse[PaginatedData[OrganisationListItem]]:
    try:
        items, total = await service.list_organisations(
            session, status=organisation_status, search=search, page=page
        )
        data = PaginatedData[OrganisationListItem](
            items=items, total=total, page=page.page, page_size=page.page_size
        )
        return success(PlatformMessage.ORGANISATIONS_LISTED, data)
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/organisations/{organisation_id}",
    operation_id="get_organisation",
    summary="Get an organisation",
    description=(
        "Platform admin only. Includes its members, modules and status history."
    ),
    responses=error_responses(
        {401: NOT_LOGGED_IN, 403: NOT_ADMIN, 404: NOT_FOUND, 422: INVALID}
    ),
)
async def get_organisation(
    organisation_id: OrganisationId, _: PlatformAdmin, session: DbSession
) -> ApiResponse[OrganisationDetail]:
    try:
        organisation = await service.get_organisation(session, organisation_id)
        return success(PlatformMessage.ORGANISATION_FETCHED, organisation)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/organisations/invite",
    status_code=status.HTTP_201_CREATED,
    operation_id="invite_organisation",
    summary="Invite a company",
    description=(
        "Platform admin only. Creates the organisation as `invited`, with the plan in "
        "`plan`. Credits start when the owner sets a password; with `customer_pays` they "
        "start after the payment. "
        "Emails the admin, and nobody else, a link to set their password, and returns "
        "it once. If `email_sent` is false the invite is still valid: "
        "copy the link or renew it."
    ),
    responses=error_responses(
        {
            400: "Unknown module or plan, or a payment amount without a note",
            401: NOT_LOGGED_IN,
            403: NOT_ADMIN,
            409: "The email already belongs to an organisation, or the payment "
            "reference is already recorded",
            422: INVALID,
            503: "The seed script has not run",
        }
    ),
)
async def invite_organisation(
    data: OrganisationInvite, admin: PlatformAdmin, session: DbSession
) -> ApiResponse[OrganisationInvited]:
    try:
        organisation_id, link = await service.invite_organisation(
            session, admin.user, data
        )
        invited = OrganisationInvited(
            organisation_id=organisation_id,
            invite_link=link.invite_link,
            expires_at=link.expires_at,
            email_sent=link.email_sent,
        )
        message = (
            PlatformMessage.ORGANISATION_INVITED
            if link.email_sent
            else PlatformMessage.ORGANISATION_INVITED_NO_EMAIL
        )
        return success(message, invited, status.HTTP_201_CREATED)
    except Exception as exc:
        raise_api_error(exc)


@router.patch(
    "/organisations/{organisation_id}",
    operation_id="update_organisation",
    summary="Edit an organisation",
    description=(
        "Platform admin only. Changes the company details in any status. Send only the "
        "fields to change. The people in it are not changed."
    ),
    responses=error_responses(
        {401: NOT_LOGGED_IN, 403: NOT_ADMIN, 404: NOT_FOUND, 422: INVALID}
    ),
)
async def update_organisation(
    organisation_id: OrganisationId,
    data: OrganisationDetailsUpdate,
    admin: PlatformAdmin,
    session: DbSession,
) -> ApiResponse[OrganisationDetail]:
    try:
        organisation = await service.update_organisation(
            session, admin.user, organisation_id, data
        )
        return success(PlatformMessage.UPDATED, organisation)
    except Exception as exc:
        raise_api_error(exc)


@router.patch(
    "/organisations/{organisation_id}/owner",
    operation_id="update_organisation_owner",
    summary="Edit the owner of an organisation",
    description=(
        "Platform admin only. Send only the fields to change. A new email is the new "
        "login: it logs the owner out everywhere and stops open password reset links. "
        "The password stays, and no email is sent. Not for an `invited` organisation, "
        "whose owner has not joined yet."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NOT_ADMIN,
            404: NOT_FOUND,
            409: "The email is already in use, or the owner has not joined yet",
            422: INVALID,
        }
    ),
)
async def update_organisation_owner(
    organisation_id: OrganisationId,
    data: OwnerUpdate,
    admin: PlatformAdmin,
    session: DbSession,
) -> ApiResponse[OrganisationDetail]:
    try:
        organisation = await service.update_owner(
            session, admin.user, organisation_id, data
        )
        return success(PlatformMessage.OWNER_UPDATED, organisation)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/organisations/{organisation_id}/activate",
    operation_id="activate_organisation",
    summary="Reactivate an organisation",
    description="Platform admin only. Works for `inactive`.",
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NOT_ADMIN,
            404: NOT_FOUND,
            409: WRONG_STATUS,
            422: INVALID,
        }
    ),
)
async def activate_organisation(
    organisation_id: OrganisationId, admin: PlatformAdmin, session: DbSession
) -> ApiResponse[OrganisationDetail]:
    try:
        organisation = await service.activate(session, admin.user, organisation_id)
        return success(PlatformMessage.ACTIVATED, organisation)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/organisations/{organisation_id}/deactivate",
    operation_id="deactivate_organisation",
    summary="Deactivate an organisation",
    description=(
        "Platform admin only. Works for `active`. Logs out everyone in it at once."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NOT_ADMIN,
            404: NOT_FOUND,
            409: WRONG_STATUS,
            422: INVALID,
        }
    ),
)
async def deactivate_organisation(
    organisation_id: OrganisationId,
    data: DeactivateRequest,
    admin: PlatformAdmin,
    session: DbSession,
) -> ApiResponse[OrganisationDetail]:
    try:
        organisation = await service.deactivate(
            session, admin.user, organisation_id, data.reason
        )
        return success(PlatformMessage.DEACTIVATED, organisation)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/organisations/{organisation_id}/renew-invite",
    operation_id="renew_owner_invite",
    summary="Get a new owner invite link",
    description=(
        "Platform admin only. Works for `invited`. Emails and returns a new link; the "
        "old link stops working."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NOT_ADMIN,
            404: NOT_FOUND,
            409: WRONG_STATUS,
            422: INVALID,
        }
    ),
)
async def renew_owner_invite(
    organisation_id: OrganisationId, admin: PlatformAdmin, session: DbSession
) -> ApiResponse[InviteLink]:
    try:
        link = await service.renew_owner_invite(session, admin.user, organisation_id)
        message = (
            OrganisationMessage.INVITE_RENEWED
            if link.email_sent
            else OrganisationMessage.INVITE_RENEWED_NO_EMAIL
        )
        return success(message, link)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/organisations/{organisation_id}/transfer-ownership",
    operation_id="transfer_organisation_ownership",
    summary="Transfer ownership of an organisation",
    description=(
        "Platform admin only. For example when the owner has left. Works for `active` "
        "and `inactive`. The new owner must be an active member."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NOT_ADMIN,
            404: NOT_FOUND,
            409: WRONG_STATUS,
            422: INVALID,
        }
    ),
)
async def transfer_organisation_ownership(
    organisation_id: OrganisationId,
    data: TransferOwnershipRequest,
    admin: PlatformAdmin,
    session: DbSession,
) -> ApiResponse[OrganisationDetail]:
    try:
        organisation = await service.transfer_ownership(
            session, admin.user, organisation_id, data.member_id
        )
        return success(OrganisationMessage.OWNERSHIP_TRANSFERRED, organisation)
    except Exception as exc:
        raise_api_error(exc)


@router.put(
    "/organisations/{organisation_id}/modules",
    operation_id="set_organisation_modules",
    summary="Change the modules of an organisation",
    description=(
        "Platform admin only. Replaces the full list, in any status. Members are affected on their next request."
    ),
    responses=error_responses(
        {
            400: UNKNOWN_MODULE,
            401: NOT_LOGGED_IN,
            403: NOT_ADMIN,
            404: NOT_FOUND,
            422: INVALID,
        }
    ),
)
async def set_organisation_modules(
    organisation_id: OrganisationId,
    data: ModulesUpdate,
    admin: PlatformAdmin,
    session: DbSession,
) -> ApiResponse[OrganisationDetail]:
    try:
        organisation = await service.update_modules(
            session, admin.user, organisation_id, data.modules
        )
        return success(PlatformMessage.MODULES_UPDATED, organisation)
    except Exception as exc:
        raise_api_error(exc)


@router.delete(
    "/organisations/{organisation_id}",
    operation_id="remove_organisation",
    summary="Delete an organisation",
    description=(
        "Platform admin only. Works in any status. Logs everyone out, removes them from "
        "the organisation and cancels its open invites and unpaid orders. It cannot be undone here. People "
        "keep their account, so the same email can register or be invited again. Ask for "
        "confirmation first."
    ),
    responses=error_responses(
        {401: NOT_LOGGED_IN, 403: NOT_ADMIN, 404: NOT_FOUND, 422: INVALID}
    ),
)
async def remove_organisation(
    organisation_id: OrganisationId, admin: PlatformAdmin, session: DbSession
) -> ApiResponse[EmptyData]:
    try:
        await service.remove(session, admin.user, organisation_id)
        return success(PlatformMessage.REMOVED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)


# Plans and payments. The other platform billing APIs are in src/billing/router.py


@router.post(
    "/organisations/{organisation_id}/plan",
    status_code=status.HTTP_201_CREATED,
    operation_id="give_plan",
    summary="Give an organisation a plan",
    description=(
        "Platform admin only. `terms` says how it is paid. A new plan adds credits and "
        "never removes the ones that are left. Replaces an order that the customer did "
        "not pay. When the owner has no login yet, they get a new link to set a "
        "password."
    ),
    responses=error_responses(
        {
            400: "The plan is not available, or a payment amount without a note",
            401: NOT_LOGGED_IN,
            403: NOT_ADMIN,
            404: NOT_FOUND,
            409: "The Free plan was used before, the customer's payment is being "
            "checked, or the payment reference is already recorded",
            422: INVALID,
        }
    ),
)
async def give_plan(
    organisation_id: OrganisationId,
    data: PlanGrant,
    admin: PlatformAdmin,
    session: DbSession,
) -> ApiResponse[PlanGiven]:
    try:
        given = await service.give_plan(session, admin.user, organisation_id, data)
        return success(PlatformMessage.PLAN_GIVEN, given, status.HTTP_201_CREATED)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/orders/{order_id}/payment",
    status_code=status.HTTP_201_CREATED,
    operation_id="record_payment",
    summary="Record a payment",
    description=(
        "Platform admin only. Call it after you saw the money in the bank account. Adds "
        "the credits, creates the invoice and emails the customer. A company that just "
        "registered gets the link to set a password."
    ),
    responses=error_responses(
        {
            400: BillingMessage.AMOUNT_NOTE_NEEDED,
            401: NOT_LOGGED_IN,
            403: NOT_ADMIN,
            404: NOT_FOUND,
            409: "The order is not open, or the reference is already recorded",
            422: INVALID,
        }
    ),
)
async def record_payment(
    order_id: Annotated[IdStr, Path(description="Order ID from the order list")],
    data: PaymentCreate,
    admin: PlatformAdmin,
    session: DbSession,
) -> ApiResponse[PaymentRecorded]:
    try:
        recorded = await service.record_payment(session, admin.user, order_id, data)
        return success(
            BillingMessage.PAYMENT_RECORDED, recorded, status.HTTP_201_CREATED
        )
    except Exception as exc:
        raise_api_error(exc)


# Overview, users and audit log


@router.get(
    "/overview",
    operation_id="get_platform_overview",
    summary="Get the numbers of the platform",
    description="Platform admin only. Organisations, revenue, credits and open orders.",
    responses=error_responses({401: NOT_LOGGED_IN, 403: NOT_ADMIN}),
)
async def get_platform_overview(
    _: PlatformAdmin, session: DbSession
) -> ApiResponse[PlatformOverview]:
    try:
        overview = await service.read_overview(session)
        return success(PlatformMessage.OVERVIEW_FETCHED, overview)
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/users",
    operation_id="list_users",
    summary="List everyone who can log in",
    description="Platform admin only. Newest first. Candidates are not here.",
    responses=error_responses({401: NOT_LOGGED_IN, 403: NOT_ADMIN, 422: INVALID}),
)
async def list_users(
    _: PlatformAdmin,
    session: DbSession,
    page: Page,
    user_status: Annotated[
        UserStatus | None,
        Query(alias="status", description="Only accounts with this status"),
    ] = None,
    organisation_id: Annotated[
        IdStr | None, Query(description="Only this organisation")
    ] = None,
    search: Annotated[
        str | None,
        Query(max_length=200, description="Part of a name, email or organisation"),
    ] = None,
) -> ApiResponse[PaginatedData[UserItem]]:
    try:
        items, total = await service.list_users(
            session,
            status=user_status,
            organisation_id=organisation_id,
            search=search,
            page=page,
        )
        data = PaginatedData[UserItem](
            items=items, total=total, page=page.page, page_size=page.page_size
        )
        return success(PlatformMessage.USERS_LISTED, data)
    except Exception as exc:
        raise_api_error(exc)


USER_ERRORS = {401: NOT_LOGGED_IN, 403: NOT_ADMIN, 404: NOT_FOUND, 422: INVALID}


@router.get(
    "/users/{user_id}",
    operation_id="get_user",
    summary="Get a user",
    description="Platform admin only. Includes their roles.",
    responses=error_responses(USER_ERRORS),
)
async def get_user(
    user_id: UserId, _: PlatformAdmin, session: DbSession
) -> ApiResponse[UserDetail]:
    try:
        user = await service.get_user(session, user_id)
        return success(PlatformMessage.USER_FETCHED, user)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/users/{user_id}/activate",
    operation_id="activate_user",
    summary="Activate a user",
    description="Platform admin only. They can log in again with their old password.",
    responses=error_responses({**USER_ERRORS, 409: PlatformMessage.ALREADY_ACTIVE}),
)
async def activate_user(
    user_id: UserId, admin: PlatformAdmin, session: DbSession
) -> ApiResponse[UserDetail]:
    try:
        user = await service.set_user_active(
            session, admin.user, user_id, is_active=True
        )
        return success(PlatformMessage.USER_ACTIVATED, user)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/users/{user_id}/deactivate",
    operation_id="deactivate_user",
    summary="Deactivate a user",
    description=(
        "Platform admin only. Logs them out everywhere at once. If they own an "
        "organisation, it keeps working: transfer the ownership when needed."
    ),
    responses=error_responses(
        {**USER_ERRORS, 409: "Already inactive, or it is your own account"}
    ),
)
async def deactivate_user(
    user_id: UserId, admin: PlatformAdmin, session: DbSession
) -> ApiResponse[UserDetail]:
    try:
        user = await service.set_user_active(
            session, admin.user, user_id, is_active=False
        )
        return success(PlatformMessage.USER_DEACTIVATED, user)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/users/{user_id}/send-password-reset",
    operation_id="send_user_password_reset",
    summary="Email a password reset link to a user",
    description=(
        "Platform admin only. At most one email a minute for each user. The link is "
        "never shown here."
    ),
    responses=error_responses({**USER_ERRORS, 503: PlatformMessage.RESET_NOT_SENT}),
)
async def send_user_password_reset(
    user_id: UserId, admin: PlatformAdmin, session: DbSession
) -> ApiResponse[EmptyData]:
    try:
        await service.send_user_reset(session, admin.user, user_id)
        return success(PlatformMessage.RESET_SENT, EmptyData())
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/audit-events",
    operation_id="list_audit_events",
    summary="Read the audit log",
    description="Platform admin only. Who changed what, newest first.",
    responses=error_responses({401: NOT_LOGGED_IN, 403: NOT_ADMIN, 422: INVALID}),
)
async def list_audit_events(
    _: PlatformAdmin,
    session: DbSession,
    page: Page,
    organisation_id: Annotated[
        IdStr | None, Query(description="Only this organisation")
    ] = None,
    action: Annotated[
        str | None,
        Query(
            max_length=200,
            description="Start of an action: `payment` finds `payment.recorded` too",
        ),
    ] = None,
    actor_id: Annotated[
        IdStr | None, Query(description="Only changes by this account")
    ] = None,
    entity_id: Annotated[
        IdStr | None, Query(description="Only changes of this record")
    ] = None,
) -> ApiResponse[PaginatedData[AuditEventRead]]:
    try:
        items, total = await service.list_audit_events(
            session,
            organisation_id=organisation_id,
            action=action,
            actor_id=actor_id,
            entity_id=entity_id,
            page=page,
        )
        data = PaginatedData[AuditEventRead](
            items=items, total=total, page=page.page, page_size=page.page_size
        )
        return success(PlatformMessage.EVENTS_LISTED, data)
    except Exception as exc:
        raise_api_error(exc)
