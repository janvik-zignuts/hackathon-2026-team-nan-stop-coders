from fastapi import status

from src.billing.constants import BillingMessage
from src.exceptions import AppError, NotFoundError


class BillingConflictError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = BillingMessage.TRY_AGAIN


class PlanNotAvailableError(AppError):
    message = BillingMessage.PLAN_NOT_AVAILABLE


class PlanCodeInUseError(BillingConflictError):
    message = BillingMessage.PLAN_CODE_IN_USE


class FreePlanFixedError(BillingConflictError):
    message = BillingMessage.FREE_PLAN_FIXED


class FreePlanUsedError(BillingConflictError):
    message = BillingMessage.FREE_PLAN_USED


class OrderNotOpenError(BillingConflictError):
    message = BillingMessage.ORDER_NOT_OPEN


class OrderBeingCheckedError(BillingConflictError):
    message = BillingMessage.ORDER_BEING_CHECKED


class ReferenceUsedError(BillingConflictError):
    message = BillingMessage.REFERENCE_USED


class AmountNoteNeededError(AppError):
    message = BillingMessage.AMOUNT_NOTE_NEEDED


class AlreadyRefundedError(BillingConflictError):
    message = BillingMessage.ALREADY_REFUNDED


class RefundReferenceNeededError(AppError):
    message = BillingMessage.REFUND_REFERENCE_NEEDED


class RefundRefusedError(BillingConflictError):
    message = BillingMessage.REFUND_REFUSED


class RefundTooHighError(AppError):
    message = BillingMessage.REFUND_TOO_HIGH


class NotEnoughCreditsError(BillingConflictError):
    message = BillingMessage.NOT_ENOUGH_CREDITS


class NoPackError(BillingConflictError):
    message = BillingMessage.NO_CREDITS_TO_ADD_TO


class CheckoutNotValidError(NotFoundError):
    message = BillingMessage.CHECKOUT_NOT_VALID
