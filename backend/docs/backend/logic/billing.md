# Billing

## Words

| Word | Table | Meaning |
|---|---|---|
| Plan | `plan` | What can be bought: price, credits, days |
| Order | `billing_order` | One plan for one organisation, with a copy of the price and credits |
| Pack | `organisation_plan` | The credits of one order, or of the Free plan |
| Payment | `payment` | Money that arrived for an order |

## Credits

- 1 credit is 1 candidate's interview. It is used when the interview starts, in the same transaction as the attempt.
- An application can never use two credits: another try and coming back are free. The database enforces this.
- Packs add up. The one that ends first is used first; the Free plan has no end date, so it comes last.
- Every change adds a `credit_transaction`. The sum of them is the sum of `credits_left`. Never change `credits_left` without one: use `_add_transaction`.
- Expired credits cannot be used from that second on. The worker writes the matching transaction within a minute.
- Every change locks the organisation row first, so two interviews cannot take the last credit.

## Orders

| Terms | Credits start | Ends |
|---|---|---|
| `customer_pays` | When the online payment arrives, or a transfer is recorded | |
| `already_paid` | At once | |
| `pay_later` | At once | Blocked from the day after `due_on` until it is paid |
| `complimentary` | At once, price 0 | |

- Credits never start before the owner has a password, so no day is lost. `start_credits` runs when the invite is accepted.
- Without an open or paid order, the organisation gets the Free plan then. Each organisation gets it once.
- One open `customer_pays` order at a time. A new one replaces it, unless the customer reported a payment.
- "I have paid" is for transfers and never adds credits. Only a platform admin who saw the money does.
- Changing a plan never changes orders or packs that exist.
- A registration cannot be replaced after its payment was made or reported.

## The payment list of the platform admin

`GET /platform/payments` has only two results: `received` and `failed`.

- **Received:** a row of `payment`. It stays `received` after a refund, and `refund_minor` shows what was paid back.
- **Failed:** a row of `failed_payment`, saved when Razorpay sends `payment.failed`. One order can have several. The order stays open, so the customer can try again. If the bank confirms the same payment later, only the received one is shown.
- Waiting, overdue and cancelled are states of an order, not of a payment. They are in `GET /platform/orders`.

## Refunds

A payment is refunded once, fully or partly. Unused credits are removed, and a credit note is created.

- **Online payment:** the refund button pays the money back through Razorpay. The payment ID is the idempotency key, so trying again never pays back twice. A refund made in the Razorpay dashboard is recorded by the webhook.
- **Other methods:** Verviq moves no money. The admin pays it back first and records the reference.
- Only the first partial refund of a payment is recorded. Make later ones in the Razorpay dashboard and note them yourself.

## Online payment with Razorpay

`src/razorpay` calls Razorpay, `src/payments` holds the steps, `src/billing` saves the result.

1. **Start** creates one Razorpay order for our order, with a fixed amount, and saves its ID in `billing_order.razorpay_order_id`. Starting again uses the same one, and first checks whether it was already paid.
2. The customer pays in the window of Razorpay. Card and bank details never reach Verviq.
3. **Confirm:** the page sends the payment ID and signature. The signature is checked with the key secret, then the payment is read from Razorpay. Only `captured` counts as paid.
4. **Webhook:** Razorpay reports the same payment by itself, so it also counts when the page was closed.

- Steps 3 and 4 can come in any order and more than once. The organisation lock and the unique payment ID save it once and send one email.
- A payment for an order that was just cancelled or replaced still counts: the customer gets the plan they paid for.
- Money that fits no open order, such as an order already paid by transfer, is written to the audit log as `payment.not_matched`. **A person must pay it back in the Razorpay dashboard.**
- Payments of other apps in the same Razorpay account are ignored.
- No database transaction stays open during a call to Razorpay.

### Set up

| Where | What |
|---|---|
| Environment | `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET` |
| Razorpay dashboard, Webhooks | Address `<backend>/api/v1/billing/webhooks/razorpay`, the same secret, events `payment.captured`, `payment.failed` and `refund.processed` |

- Without both keys, `can_pay_online` is false and only a transfer is offered.
- Razorpay repeats a failed webhook for 24 hours and then switches it off. Switch it on again in the dashboard.
- Test and live keys do not share orders. An order whose payment was started with test keys cannot be paid with live ones: create a new order.

## GST and invoices

- GST is charged only when `BILLING_GST_NUMBER` is set. Its first two digits are the seller's state.
- Same state: half central, half state GST. Another state: interstate GST. A buyer without billing details counts as the same state.
- Numbers count up without gaps in each financial year, from April to March: `INV/26-27/00001`, `CN/26-27/00001`.
- An invoice keeps a copy of the seller, buyer and plan, and never changes.
- An accountant must confirm the rate, the service code and the layout before real invoices are sent.

## Warnings by email

The worker emails the owner once for each pack: at 20% left, at 0, and 5 days before unused credits end.
