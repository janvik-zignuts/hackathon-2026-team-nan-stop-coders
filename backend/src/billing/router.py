from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, status

from src.auth.dependencies import DbSession, Owner, PlatformAdmin
from src.billing import service
from src.billing.constants import BillingMessage, OrderStatus, PaymentResult
from src.billing.schemas import (
    AdminOrder,
    AdminPlan,
    AdminPlans,
    BillingDetails,
    BillingOverview,
    CancelOrder,
    CheckoutDetails,
    CheckoutRead,
    CheckoutReport,
    CheckoutRequest,
    CreditAdjustment,
    CreditSummary,
    CreditTransactionRead,
    InvoiceItem,
    InvoiceRead,
    OrderCreate,
    OrderRead,
    PaymentRead,
    PaymentReport,
    PlanCreate,
    PlanUpdate,
    PublicPlans,
    RefundCreate,
)
from src.exceptions import raise_api_error
from src.pagination import PaginatedData, PaginationParams, pagination_params
from src.schemas import ApiResponse, IdStr, error_responses, success

public_router = APIRouter(tags=["plans"])
owner_router = APIRouter(prefix="/billing", tags=["billing"])
platform_router = APIRouter(prefix="/platform", tags=["platform billing"])

Page = Annotated[PaginationParams, Depends(pagination_params)]
OrderId = Annotated[IdStr, Path(description="Order ID")]
OrganisationId = Annotated[IdStr, Path(description="Organisation ID")]
Search = Annotated[
    str | None,
    Query(max_length=200, description="Part of a reference or organisation name"),
]
OnlyOrganisation = Annotated[
    IdStr | None, Query(alias="organisation_id", description="Only this organisation")
]

WRONG_ORIGIN = "The request did not come from the frontend"
INVALID = "Validation failed"
OWNER_ERRORS = {
    401: "Not logged in, or the session has ended",
    403: "Not the owner, the organisation is not active, or wrong origin",
    422: INVALID,
}
ADMIN_ERRORS = {
    401: "Not logged in, or the session has ended",
    403: "Not a platform admin, or wrong origin",
    422: INVALID,
}
CHECKOUT_ERRORS = {
    403: WRONG_ORIGIN,
    404: "The link is not valid, is older than 30 days, or the owner has a login now",
    422: INVALID,
}
OWNER = "Only the owner of the organisation."
ADMIN = "Platform admin only."
LINK = "Public: the token of the payment link is the only credential."


# Public


@public_router.get(
    "/plans",
    operation_id="list_public_plans",
    summary="List the plans to choose from",
    description="Public. For the landing page and the register form.",
)
async def list_public_plans(session: DbSession) -> ApiResponse[PublicPlans]:
    try:
        items = await service.list_public_plans(session)
        return success(BillingMessage.PLANS_LISTED, PublicPlans(items=items))
    except Exception as exc:
        raise_api_error(exc)


@public_router.post(
    "/checkout",
    operation_id="open_checkout",
    summary="Open the payment page of a new company",
    description=(
        f"{LINK} It goes in the body so that it stays out of server logs. Works until "
        "the owner sets a password."
    ),
    responses=error_responses(CHECKOUT_ERRORS),
)
async def open_checkout(
    data: CheckoutRequest, session: DbSession
) -> ApiResponse[CheckoutRead]:
    try:
        checkout = await service.read_checkout(session, data.token.get_secret_value())
        return success(BillingMessage.ORDER_FETCHED, checkout)
    except Exception as exc:
        raise_api_error(exc)


@public_router.post(
    "/checkout/billing-details",
    operation_id="save_checkout_billing_details",
    summary="Save who the invoice is for, before the first login",
    description=f"{LINK} Replaces the details. The total to pay does not change.",
    responses=error_responses({**CHECKOUT_ERRORS, 409: BillingMessage.ORDER_NOT_OPEN}),
)
async def save_checkout_billing_details(
    data: CheckoutDetails, session: DbSession
) -> ApiResponse[CheckoutRead]:
    try:
        checkout = await service.save_checkout_details(
            session, data.token.get_secret_value(), data.billing_details
        )
        return success(BillingMessage.DETAILS_SAVED, checkout)
    except Exception as exc:
        raise_api_error(exc)


@public_router.post(
    "/checkout/report-payment",
    operation_id="report_checkout_payment",
    summary="Tell Verviq that the money was sent, before the first login",
    description=(
        f"{LINK} Does not confirm anything: a platform admin checks the bank account "
        "first. The link to set a password is emailed after that."
    ),
    responses=error_responses({**CHECKOUT_ERRORS, 409: BillingMessage.ORDER_NOT_OPEN}),
)
async def report_checkout_payment(
    data: CheckoutReport, session: DbSession
) -> ApiResponse[CheckoutRead]:
    try:
        checkout = await service.report_checkout_payment(
            session, data.token.get_secret_value(), data.reference
        )
        return success(BillingMessage.PAYMENT_REPORTED, checkout)
    except Exception as exc:
        raise_api_error(exc)


# The owner of an organisation


@owner_router.get(
    "",
    operation_id="get_billing",
    summary="Open the billing page",
    description=f"{OWNER} Credits, running packs, the open order and billing details.",
    responses=error_responses(OWNER_ERRORS),
)
async def get_billing(
    context: Owner, session: DbSession
) -> ApiResponse[BillingOverview]:
    try:
        overview = await service.read_overview(session, context.organisation_id)
        return success(BillingMessage.BILLING_FETCHED, overview)
    except Exception as exc:
        raise_api_error(exc)


@owner_router.put(
    "/details",
    operation_id="save_billing_details",
    summary="Save who the invoices are for",
    description=f"{OWNER} Used for new invoices. Older ones do not change.",
    responses=error_responses(OWNER_ERRORS),
)
async def save_billing_details(
    data: BillingDetails, context: Owner, session: DbSession
) -> ApiResponse[BillingDetails]:
    try:
        details = await service.save_billing_details(
            session, context.user, context.organisation_id, data
        )
        return success(BillingMessage.DETAILS_SAVED, details)
    except Exception as exc:
        raise_api_error(exc)


@owner_router.get(
    "/credit-transactions",
    operation_id="list_own_credit_transactions",
    summary="List every change of the credits",
    description=f"{OWNER} Newest first.",
    responses=error_responses(OWNER_ERRORS),
)
async def list_own_credit_transactions(
    context: Owner, session: DbSession, page: Page
) -> ApiResponse[PaginatedData[CreditTransactionRead]]:
    try:
        items, total = await service.list_transactions(
            session, context.organisation_id, page
        )
        data = PaginatedData[CreditTransactionRead](
            items=items, total=total, page=page.page, page_size=page.page_size
        )
        return success(BillingMessage.CREDITS_FETCHED, data)
    except Exception as exc:
        raise_api_error(exc)


@owner_router.get(
    "/orders",
    operation_id="list_own_orders",
    summary="List the orders of the organisation",
    description=f"{OWNER} Newest first.",
    responses=error_responses(OWNER_ERRORS),
)
async def list_own_orders(
    context: Owner, session: DbSession, page: Page
) -> ApiResponse[PaginatedData[OrderRead]]:
    try:
        items, total = await service.list_own_orders(
            session, context.organisation_id, page
        )
        data = PaginatedData[OrderRead](
            items=items, total=total, page=page.page, page_size=page.page_size
        )
        return success(BillingMessage.ORDERS_LISTED, data)
    except Exception as exc:
        raise_api_error(exc)


@owner_router.post(
    "/orders",
    status_code=status.HTTP_201_CREATED,
    operation_id="create_order",
    summary="Buy a plan",
    description=(
        f"{OWNER} The price is fixed now. An older order that was not paid is replaced. "
        "Credits are added when the payment is confirmed."
    ),
    responses=error_responses(
        {
            **OWNER_ERRORS,
            400: BillingMessage.PLAN_NOT_AVAILABLE,
            409: BillingMessage.ORDER_BEING_CHECKED,
        }
    ),
)
async def create_order(
    data: OrderCreate, context: Owner, session: DbSession
) -> ApiResponse[OrderRead]:
    try:
        order = await service.create_order(
            session, context.user, context.organisation_id, data.plan_code
        )
        return success(BillingMessage.ORDER_CREATED, order, status.HTTP_201_CREATED)
    except Exception as exc:
        raise_api_error(exc)


@owner_router.post(
    "/orders/{order_id}/report-payment",
    operation_id="report_payment",
    summary="Tell Verviq that the money was sent",
    description=(
        f"{OWNER} Does not confirm anything: a platform admin checks the bank account "
        "first."
    ),
    responses=error_responses(
        {**OWNER_ERRORS, 404: "Not found", 409: BillingMessage.ORDER_NOT_OPEN}
    ),
)
async def report_payment(
    order_id: OrderId, data: PaymentReport, context: Owner, session: DbSession
) -> ApiResponse[OrderRead]:
    try:
        order = await service.report_payment(
            session, context.user, context.organisation_id, order_id, data.reference
        )
        return success(BillingMessage.PAYMENT_REPORTED, order)
    except Exception as exc:
        raise_api_error(exc)


@owner_router.post(
    "/orders/{order_id}/cancel",
    operation_id="cancel_own_order",
    summary="Cancel an unpaid order",
    description=f"{OWNER} Not possible after the payment was reported.",
    responses=error_responses(
        {**OWNER_ERRORS, 404: "Not found", 409: BillingMessage.ORDER_NOT_OPEN}
    ),
)
async def cancel_own_order(
    order_id: OrderId, context: Owner, session: DbSession
) -> ApiResponse[OrderRead]:
    try:
        order = await service.cancel_own_order(
            session, context.user, context.organisation_id, order_id
        )
        return success(BillingMessage.ORDER_CANCELLED, order)
    except Exception as exc:
        raise_api_error(exc)


@owner_router.post(
    "/switch-to-free",
    operation_id="switch_to_free",
    summary="Use the Free plan instead of paying",
    description=(
        f"{OWNER} Cancels the unpaid order. Works once for each organisation: see "
        "`can_use_free_plan`."
    ),
    responses=error_responses({**OWNER_ERRORS, 409: BillingMessage.FREE_PLAN_USED}),
)
async def switch_to_free(
    context: Owner, session: DbSession
) -> ApiResponse[BillingOverview]:
    try:
        overview = await service.switch_to_free(
            session, context.user, context.organisation_id
        )
        return success(BillingMessage.FREE_PLAN_STARTED, overview)
    except Exception as exc:
        raise_api_error(exc)


@owner_router.get(
    "/invoices",
    operation_id="list_own_invoices",
    summary="List the invoices of the organisation",
    description=f"{OWNER} Also credit notes. Newest first.",
    responses=error_responses(OWNER_ERRORS),
)
async def list_own_invoices(
    context: Owner, session: DbSession, page: Page
) -> ApiResponse[PaginatedData[InvoiceItem]]:
    try:
        items, total = await service.list_invoices(
            session, context.organisation_id, page
        )
        data = PaginatedData[InvoiceItem](
            items=items, total=total, page=page.page, page_size=page.page_size
        )
        return success(BillingMessage.INVOICES_LISTED, data)
    except Exception as exc:
        raise_api_error(exc)


@owner_router.get(
    "/invoices/{invoice_id}",
    operation_id="get_own_invoice",
    summary="Get an invoice to show or print",
    description=OWNER,
    responses=error_responses({**OWNER_ERRORS, 404: "Not found"}),
)
async def get_own_invoice(
    invoice_id: Annotated[IdStr, Path(description="Invoice ID")],
    context: Owner,
    session: DbSession,
) -> ApiResponse[InvoiceRead]:
    try:
        invoice = await service.get_invoice(
            session, invoice_id, organisation_id=context.organisation_id
        )
        return success(BillingMessage.INVOICE_FETCHED, invoice)
    except Exception as exc:
        raise_api_error(exc)


# The platform admin. Recording a payment and giving a plan are in platform_admin,
# because they can also email the link to set a password


@platform_router.get(
    "/plans",
    operation_id="list_plans",
    summary="List all plans",
    description=f"{ADMIN} Also retired plans and plans that only you can give.",
    responses=error_responses(ADMIN_ERRORS),
)
async def list_plans(_: PlatformAdmin, session: DbSession) -> ApiResponse[AdminPlans]:
    try:
        items = await service.list_plans(session)
        return success(BillingMessage.PLANS_LISTED, AdminPlans(items=items))
    except Exception as exc:
        raise_api_error(exc)


@platform_router.post(
    "/plans",
    status_code=status.HTTP_201_CREATED,
    operation_id="create_plan",
    summary="Create a plan",
    description=f"{ADMIN} For one large customer, set `is_public` to false.",
    responses=error_responses({**ADMIN_ERRORS, 409: BillingMessage.PLAN_CODE_IN_USE}),
)
async def create_plan(
    data: PlanCreate, admin: PlatformAdmin, session: DbSession
) -> ApiResponse[AdminPlan]:
    try:
        plan = await service.create_plan(session, admin.user, data)
        return success(BillingMessage.PLAN_CREATED, plan, status.HTTP_201_CREATED)
    except Exception as exc:
        raise_api_error(exc)


@platform_router.patch(
    "/plans/{plan_id}",
    operation_id="update_plan",
    summary="Edit or retire a plan",
    description=(
        f"{ADMIN} Changes new purchases only: orders and credits that exist stay the "
        "same. `is_active: false` retires the plan. Plans are never deleted."
    ),
    responses=error_responses(
        {**ADMIN_ERRORS, 404: "Not found", 409: BillingMessage.FREE_PLAN_FIXED}
    ),
)
async def update_plan(
    plan_id: Annotated[IdStr, Path(description="Plan ID")],
    data: PlanUpdate,
    admin: PlatformAdmin,
    session: DbSession,
) -> ApiResponse[AdminPlan]:
    try:
        plan = await service.update_plan(session, admin.user, plan_id, data)
        return success(BillingMessage.PLAN_UPDATED, plan)
    except Exception as exc:
        raise_api_error(exc)


@platform_router.get(
    "/orders",
    operation_id="list_orders",
    summary="List orders of all organisations",
    description=(
        f"{ADMIN} Newest first. `payment_reported=true` lists the payments to check."
    ),
    responses=error_responses(ADMIN_ERRORS),
)
async def list_orders(
    _: PlatformAdmin,
    session: DbSession,
    page: Page,
    organisation_id: OnlyOrganisation = None,
    order_status: Annotated[
        OrderStatus | None,
        Query(alias="status", description="Only orders with this status"),
    ] = None,
    payment_reported: Annotated[
        bool | None,
        Query(description="Unpaid orders whose customer did or did not report it"),
    ] = None,
    search: Search = None,
) -> ApiResponse[PaginatedData[AdminOrder]]:
    try:
        items, total = await service.list_orders(
            session,
            organisation_id=organisation_id,
            status=order_status,
            payment_reported=payment_reported,
            search=search,
            page=page,
        )
        data = PaginatedData[AdminOrder](
            items=items, total=total, page=page.page, page_size=page.page_size
        )
        return success(BillingMessage.ORDERS_LISTED, data)
    except Exception as exc:
        raise_api_error(exc)


@platform_router.get(
    "/orders/{order_id}",
    operation_id="get_order",
    summary="Get an order",
    description=ADMIN,
    responses=error_responses({**ADMIN_ERRORS, 404: "Not found"}),
)
async def get_order(
    order_id: OrderId, _: PlatformAdmin, session: DbSession
) -> ApiResponse[AdminOrder]:
    try:
        order = await service.get_order(session, order_id)
        return success(BillingMessage.ORDER_FETCHED, order)
    except Exception as exc:
        raise_api_error(exc)


@platform_router.post(
    "/orders/{order_id}/cancel",
    operation_id="cancel_order",
    summary="Cancel an unpaid order",
    description=(
        f"{ADMIN} Unused credits of a `pay_later` order are removed. Refund a paid "
        "order instead."
    ),
    responses=error_responses(
        {**ADMIN_ERRORS, 404: "Not found", 409: BillingMessage.ORDER_NOT_OPEN}
    ),
)
async def cancel_order(
    order_id: OrderId, data: CancelOrder, admin: PlatformAdmin, session: DbSession
) -> ApiResponse[AdminOrder]:
    try:
        order = await service.cancel_order(session, admin.user, order_id, data.reason)
        return success(BillingMessage.ORDER_CANCELLED, order)
    except Exception as exc:
        raise_api_error(exc)


@platform_router.get(
    "/payments",
    operation_id="list_payments",
    summary="List payments of all organisations",
    description=(
        f"{ADMIN} Only payments that worked (`received`) or did not (`failed`), latest "
        "day first. Open, cancelled and overdue ones are orders."
    ),
    responses=error_responses(ADMIN_ERRORS),
)
async def list_payments(
    _: PlatformAdmin,
    session: DbSession,
    page: Page,
    organisation_id: OnlyOrganisation = None,
    payment_status: Annotated[
        PaymentResult | None,
        Query(alias="status", description="Only payments with this status"),
    ] = None,
    search: Search = None,
) -> ApiResponse[PaginatedData[PaymentRead]]:
    try:
        items, total = await service.list_payments(
            session,
            organisation_id=organisation_id,
            status=payment_status,
            search=search,
            page=page,
        )
        data = PaginatedData[PaymentRead](
            items=items, total=total, page=page.page, page_size=page.page_size
        )
        return success(BillingMessage.PAYMENTS_LISTED, data)
    except Exception as exc:
        raise_api_error(exc)


@platform_router.post(
    "/payments/{payment_id}/refund",
    operation_id="refund_payment",
    summary="Refund a payment",
    description=(
        f"{ADMIN} **Pays the money back** when `method` is `razorpay`. For other methods "
        "pay it back in the bank first: this only records it. Removes the unused credits "
        "of the order and creates a credit note. It cannot be undone."
    ),
    responses=error_responses(
        {
            **ADMIN_ERRORS,
            400: "The refund is too high, or `reference` is missing for a transfer",
            404: "Not found",
            409: "Already refunded, or Razorpay refused it",
            503: "Razorpay cannot be reached. Trying again never pays back twice",
        }
    ),
)
async def refund_payment(
    payment_id: Annotated[IdStr, Path(description="Payment ID")],
    data: RefundCreate,
    admin: PlatformAdmin,
    session: DbSession,
) -> ApiResponse[PaymentRead]:
    try:
        payment = await service.refund_payment(session, admin.user, payment_id, data)
        return success(BillingMessage.PAYMENT_REFUNDED, payment)
    except Exception as exc:
        raise_api_error(exc)


@platform_router.get(
    "/organisations/{organisation_id}/credits",
    operation_id="get_organisation_credits",
    summary="Get the credits of an organisation",
    description=f"{ADMIN} What can be used now, and the running packs.",
    responses=error_responses(ADMIN_ERRORS),
)
async def get_organisation_credits(
    organisation_id: OrganisationId, _: PlatformAdmin, session: DbSession
) -> ApiResponse[CreditSummary]:
    try:
        credits = await service.read_credits(session, organisation_id)
        return success(BillingMessage.CREDITS_FETCHED, credits)
    except Exception as exc:
        raise_api_error(exc)


@platform_router.get(
    "/organisations/{organisation_id}/credit-transactions",
    operation_id="list_credit_transactions",
    summary="List every change of an organisation's credits",
    description=f"{ADMIN} Newest first.",
    responses=error_responses(ADMIN_ERRORS),
)
async def list_credit_transactions(
    organisation_id: OrganisationId, _: PlatformAdmin, session: DbSession, page: Page
) -> ApiResponse[PaginatedData[CreditTransactionRead]]:
    try:
        items, total = await service.list_transactions(session, organisation_id, page)
        data = PaginatedData[CreditTransactionRead](
            items=items, total=total, page=page.page, page_size=page.page_size
        )
        return success(BillingMessage.CREDITS_FETCHED, data)
    except Exception as exc:
        raise_api_error(exc)


@platform_router.post(
    "/organisations/{organisation_id}/credit-adjustments",
    operation_id="adjust_credits",
    summary="Add or remove credits",
    description=(
        f"{ADMIN} For example to give a credit back after a technical problem. The "
        "history keeps the reason."
    ),
    responses=error_responses(
        {**ADMIN_ERRORS, 404: "Not found", 409: BillingMessage.NOT_ENOUGH_CREDITS}
    ),
)
async def adjust_credits(
    organisation_id: OrganisationId,
    data: CreditAdjustment,
    admin: PlatformAdmin,
    session: DbSession,
) -> ApiResponse[CreditSummary]:
    try:
        credits = await service.adjust_credits(
            session, admin.user, organisation_id, data
        )
        return success(BillingMessage.CREDITS_ADJUSTED, credits)
    except Exception as exc:
        raise_api_error(exc)


@platform_router.get(
    "/invoices",
    operation_id="list_invoices",
    summary="List invoices",
    description=f"{ADMIN} Also credit notes. Newest first.",
    responses=error_responses(ADMIN_ERRORS),
)
async def list_invoices(
    _: PlatformAdmin,
    session: DbSession,
    page: Page,
    organisation_id: OnlyOrganisation = None,
) -> ApiResponse[PaginatedData[InvoiceItem]]:
    try:
        items, total = await service.list_invoices(session, organisation_id, page)
        data = PaginatedData[InvoiceItem](
            items=items, total=total, page=page.page, page_size=page.page_size
        )
        return success(BillingMessage.INVOICES_LISTED, data)
    except Exception as exc:
        raise_api_error(exc)


@platform_router.get(
    "/invoices/{invoice_id}",
    operation_id="get_invoice",
    summary="Get an invoice to show or print",
    description=ADMIN,
    responses=error_responses({**ADMIN_ERRORS, 404: "Not found"}),
)
async def get_invoice(
    invoice_id: Annotated[IdStr, Path(description="Invoice ID")],
    _: PlatformAdmin,
    session: DbSession,
) -> ApiResponse[InvoiceRead]:
    try:
        invoice = await service.get_invoice(session, invoice_id, organisation_id=None)
        return success(BillingMessage.INVOICE_FETCHED, invoice)
    except Exception as exc:
        raise_api_error(exc)
