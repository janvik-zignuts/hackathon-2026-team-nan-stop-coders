# Plans, payments, credits and invoices: change 01, only received and failed payments

- **Date:** 2026-12-25
- **Status:** implemented on `fix/admin-payment-list`; not merged or deployed; static checks only, not run
- **Changes:** [initial note](2026-12-25-billing-initial.md)
- **Before use:** run `alembic upgrade head`, and turn on the event `payment.failed` for the webhook in the Razorpay dashboard

`GET /platform/payments` (`list_payments`, platform admin only):

| | Before | Now |
|---|---|---|
| `status`, in the answer and as filter | `received`, `refunded` | `received`, `failed` |
| Refunded payments | `status: refunded` | `status: received`, with `refund_minor` above 0 |
| Failed online payments | Not saved | In the list, with the new field `failure_reason` |

- **Breaking:** `?status=refunded` gives 422. A client that does not know `failed` must add it.
- Offer "Refund" only when `status` is `received` **and** `refund_minor` is 0.
- For `failed`, `paid_on` is the day the customer tried. `failure_reason` can be empty.
- Payments that failed before this change were not saved, so they do not show.
- `GET /platform/orders` did not change. Waiting, overdue and cancelled are only there.

Changed in the frontend: `/admin/payments` opens with the payments, and the orders are one choice further. Links that filter orders send `tab=orders`.
