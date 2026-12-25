# Plans, orders, credits and invoices

- **Date:** 2026-12-25
- **Status:** written on `feat/api-billing-admin-analytics`; not merged or deployed; endpoints called on a local server on 2026-12-25, with a payment and refund in Razorpay test mode. Webhook only tried with events we signed ourselves
- **Base path:** `/api/v1`. Writes need the usual `Origin` header; cookies as in [login](2026-12-25-auth-initial.md)
- **Rules in detail:** [billing](../../backend/logic/billing.md)

Money is always in **paise**: 499900 is ₹4,999.00. Customers pay online with Razorpay, which is confirmed at once, or by bank transfer or UPI, which a platform admin confirms.

## Plans: `GET /plans`

Public. `data.items` has `code`, `name`, `description`, `price_minor`, `currency`, `included_credits`, `valid_days` (null: no end date), and `tax_percent`, `tax_minor`, `total_minor`. Use it for the landing page and the register form. Do not write prices in the frontend.

## Payment page before the first login: `/checkout#token=...`

Public. Read the token from the address and send it in the body.

| API | Body | Does |
|---|---|---|
| `POST /checkout` | `token` | Opens the page |
| `POST /checkout/billing-details` | `token`, `billing_details` | Saves who the invoice is for |
| `POST /checkout/online-payment` | `token` | Starts an online payment, see [Pay online](#pay-online) |
| `POST /checkout/online-payment/confirm` | `token` and what Razorpay returned | Finishes it |
| `POST /checkout/report-payment` | `token`, `reference` | "I have paid" by transfer, with the transfer number |
| `POST /checkout/switch-to-free` | `token` | Cancels the order; returns `set_password_link` to open next |

All except `online-payment` and `switch-to-free` return:

```json
{
  "status_code": 200,
  "message": "Order fetched successfully.",
  "data": {
    "organisation_name": "Example Labs",
    "order": {
      "id": "550e8400-e29b-41d4-a716-446655440000",
      "reference": "VQ7KM2QXRT",
      "plan_name": "Growth",
      "credits": 200,
      "valid_days": 90,
      "price_minor": 1499900,
      "tax_percent": 0,
      "tax_minor": 0,
      "total_minor": 1499900,
      "currency": "INR",
      "terms": "customer_pays",
      "status": "awaiting_payment",
      "due_on": null,
      "customer_reference": null,
      "payment_reported_at": null,
      "paid_at": null,
      "created_at": "2026-12-25T10:00:00Z"
    },
    "pay_to": {
      "account_name": "Example Seller",
      "account_number": "000000000000",
      "ifsc": "EXAM0000000",
      "upi_id": "example@upi"
    },
    "can_pay_online": true,
    "billing_details": null,
    "states": [{"code": "24", "name": "Gujarat"}]
  }
}
```

What to show:

1. The plan, price, GST and total. Hide the GST line when `tax_percent` is 0.
2. `can_pay_online` is true: a "Pay online" button first, and the transfer as another way. False: only the transfer.
3. `pay_to`, and "Add `reference` to your transfer". When `pay_to` is null, say that Verviq will email the payment details.
4. `payment_reported_at` is not null: "We are checking your payment. We'll email you a link to set your password." Hide the pay and free buttons.
5. `status` is `paid`: "Payment confirmed. Please open the link in your email."
6. `status` is `cancelled`: send them to the register page.

| Status | Meaning |
|---|---|
| 404 | Wrong link, older than 30 days, or the owner has a login now. Offer login and register |
| 409 | The order is not open, or the payment is being checked. Show `message` |

`billing_details` is `name`, `address`, `state_code` and optional `gst_number`, whose first two digits must be the state code.

## Pay online

The same three steps on `/checkout` and on `/billing`. The owner uses `POST /billing/orders/{id}/online-payment` and `.../online-payment/confirm`, without `token`.

**1. Start.** The answer has everything the window needs:

```json
{
  "status_code": 200,
  "message": "Payment is ready.",
  "data": {
    "key_id": "rzp_test_EXAMPLE",
    "razorpay_order_id": "order_EXAMPLE",
    "amount_minor": 1499900,
    "currency": "INR",
    "name": "Verviq",
    "description": "Growth plan, VQ7KM2QXRT"
  }
}
```

**2. Open the window.** Load `https://checkout.razorpay.com/v1/checkout.js` once:

```js
new window.Razorpay({
  key: data.key_id,
  order_id: data.razorpay_order_id,
  amount: data.amount_minor,
  currency: data.currency,
  name: data.name,
  description: data.description,
  handler: (result) => confirm(result),
}).open();
```

**3. Confirm.** Send `razorpay_payment_id` and `razorpay_signature` from `result` without changes. `razorpay_order_id` is not needed. `/checkout` returns the checkout data and `/billing` returns the order:

- `status` is `paid`: show the success screen. On `/checkout`, say that the link to set a password was emailed.
- `status` is still `awaiting_payment`: show `message`. The bank is still confirming.
- The call failed or the page was closed: nothing is lost, Razorpay also tells the backend. Load the page again after a few seconds before offering to pay again.

| Status | Meaning |
|---|---|
| 400 | The payment could not be verified. Show `message`; do not offer to pay again at once |
| 409 | The order is paid or cancelled, or a transfer is being checked. Load the page again |
| 503 | Razorpay cannot be reached or is not set up. Offer the transfer |

Never use the price from the page: the backend and Razorpay fix the amount. With test keys, no real money moves. `POST /billing/webhooks/razorpay` is only for Razorpay.

## Billing page of the owner

Only the owner. Others get 403, so show the menu item only when `is_owner` is true. **The emails link to `/billing`.**

| API | Does |
|---|---|
| `GET /billing` | `credits_left`, running `packs`, `plan`, `open_order`, `can_use_free_plan`, `can_pay_online`, `pay_to`, `billing_details`, `states` |
| `PUT /billing/details` | Saves the billing details for new invoices |
| `POST /billing/orders` | Body `plan_code`. Buys a plan; replaces an unpaid order |
| `GET /billing/orders` | Order history |
| `POST /billing/orders/{id}/online-payment`, `.../confirm` | See [Pay online](#pay-online). Also for `pay_later` orders |
| `POST /billing/orders/{id}/report-payment` | Body `reference`, for a transfer |
| `POST /billing/orders/{id}/cancel` | Not after a payment was reported |
| `POST /billing/switch-to-free` | Once for each organisation, see `can_use_free_plan` |
| `GET /billing/credit-transactions` | Every change of the credits |
| `GET /billing/invoices`, `GET /billing/invoices/{id}` | Invoices and credit notes, as data to show and print |

- After login, open Billing for an owner whose `open_order` is not null and whose `credits_left` is 0.
- A pack with `is_blocked` has an overdue payment. Say so next to it.
- Lists have `page` and `page_size` and return `items`, `total`, `page`, `page_size`.

## Platform admin

| API | Does |
|---|---|
| `GET /platform/plans`, `POST /platform/plans`, `PATCH /platform/plans/{id}` | Plans. `is_public: false` is a custom plan, `is_active: false` retires it. The Free plan cannot get a price or be retired |
| `GET /platform/orders`, `GET /platform/orders/{id}` | Filters: `status`, `organisation_id`, `payment_reported`, `search` |
| `POST /platform/orders/{id}/payment` | Confirms a transfer: `method`, `reference`, `paid_on`, optional `amount_minor`, `note` |
| `POST /platform/orders/{id}/cancel` | Unpaid orders only |
| `GET /platform/payments` | Filters: `status`, `organisation_id`, `search` |
| `POST /platform/payments/{id}/refund` | `reason`, optional `amount_minor`. `method` is `razorpay`: **pays the money back**, so ask for confirmation. Other methods: needs `reference` and only records it |
| `GET /platform/organisations/{id}/credits`, `.../credit-transactions` | Credits of one organisation |
| `POST /platform/organisations/{id}/credit-adjustments` | `amount` (below 0 takes credits) and `reason` |
| `GET /platform/invoices`, `GET /platform/invoices/{id}` | All invoices |

- `payment_reported=true` is the list "Payments to check".
- `method` is `bank_transfer`, `upi`, `cheque` or `other`. Payments also show `razorpay`, which nobody can enter. A `reference` can be used once for each method.
- When the amount differs from the order, for example because of TDS, `note` is needed (400).
- The answer of a recorded payment has `set_password_link` when the company had no login yet, so the admin can copy it when `email_sent` is false.

## Settings, by name only

`BILLING_SELLER_NAME`, `BILLING_SELLER_ADDRESS`, `BILLING_GST_NUMBER`, `BILLING_GST_PERCENT`, `BILLING_SERVICE_CODE`, `BILLING_BANK_ACCOUNT_NAME`, `BILLING_BANK_ACCOUNT_NUMBER`, `BILLING_BANK_IFSC`, `BILLING_UPI_ID`. All can be empty. Without a GST number, no GST is charged.

`RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET` and `RAZORPAY_WEBHOOK_SECRET` turn on online payment. The `STRIPE_*` keys exist for later; nothing uses them.

## Limits

- No PDF of an invoice, no automatic renewal.
- The emails about low, empty and ending credits come from the worker, so it must be running.
