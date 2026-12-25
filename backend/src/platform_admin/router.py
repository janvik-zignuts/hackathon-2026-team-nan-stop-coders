from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, status

from src.auth.dependencies import DbSession, PlatformAdmin
from src.exceptions import raise_api_error
from src.organisations.constants import OrganisationMessage, OrganisationStatus
from src.organisations.schemas import InviteLink, TransferOwnershipRequest
from src.pagination import PaginatedData, PaginationParams, pagination_params
from src.platform_admin import service
from src.platform_admin.constants import PlatformMessage
from src.platform_admin.schemas import (
    DeactivateRequest,
    ModulesUpdate,
    OrganisationDetail,
    OrganisationInvite,
    OrganisationInvited,
    OrganisationListItem,
    RejectRequest,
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
        "Platform admin only. Creates the organisation as `invited`, emails the owner "
        "link and returns it once. If `email_sent` is false the invite is still valid: "
        "copy the link or renew it."
    ),
    responses=error_responses(
        {
            400: UNKNOWN_MODULE,
            401: NOT_LOGGED_IN,
            403: NOT_ADMIN,
            409: "The email already belongs to an organisation",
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


@router.post(
    "/organisations/{organisation_id}/approve",
    operation_id="approve_organisation",
    summary="Approve a request",
    description=(
        "Platform admin only. Sets the modules and makes the organisation active. Works"
        " for `pending` and `rejected`."
    ),
    responses=error_responses(
        {
            400: UNKNOWN_MODULE,
            401: NOT_LOGGED_IN,
            403: NOT_ADMIN,
            404: NOT_FOUND,
            409: WRONG_STATUS,
            422: INVALID,
        }
    ),
)
async def approve_organisation(
    organisation_id: OrganisationId,
    data: ModulesUpdate,
    admin: PlatformAdmin,
    session: DbSession,
) -> ApiResponse[OrganisationDetail]:
    try:
        organisation = await service.approve(
            session, admin.user, organisation_id, data.modules
        )
        return success(PlatformMessage.APPROVED, organisation)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/organisations/{organisation_id}/reject",
    operation_id="reject_organisation",
    summary="Reject a request",
    description=(
        "Platform admin only. Works for `pending`. It can still be approved later."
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
async def reject_organisation(
    organisation_id: OrganisationId,
    data: RejectRequest,
    admin: PlatformAdmin,
    session: DbSession,
) -> ApiResponse[OrganisationDetail]:
    try:
        organisation = await service.reject(
            session, admin.user, organisation_id, data.reason
        )
        return success(PlatformMessage.REJECTED, organisation)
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
        "Platform admin only. Replaces the full list. Works for `active`, `inactive` "
        "and `invited`. Members are affected on their next request."
    ),
    responses=error_responses(
        {
            400: UNKNOWN_MODULE,
            401: NOT_LOGGED_IN,
            403: NOT_ADMIN,
            404: NOT_FOUND,
            409: WRONG_STATUS,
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
    summary="Remove a request or an invited company",
    description=(
        "Platform admin only. Works for `pending`, `rejected` and `invited`. Also removes "
        "the account that sent the request and cancels the owner invite, so the email can "
        "be used again. A removed request cannot be approved later."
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
async def remove_organisation(
    organisation_id: OrganisationId, admin: PlatformAdmin, session: DbSession
) -> ApiResponse[EmptyData]:
    try:
        await service.remove(session, admin.user, organisation_id)
        return success(PlatformMessage.REMOVED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)
