# Organisations, team and platform admin: change 04

- **Date:** 2026-12-25
- **Status:** written on `feat/api-billing-admin-analytics`; not merged or deployed; endpoints called on a local server on 2026-12-25
- **Adds to:** [change 03](2026-12-25-organisations-change-03.md)
- **Breaking changes:** yes. The register answer has a new shape, and `plan` has no `limits` any more.

## Register: `POST /api/v1/organisations/register`

The body has one new optional field, `plan_code`: the `code` of a plan from `GET /plans`. Without it, the company gets the Free plan.

| `data` | Free plan | Paid plan |
|---|---|---|
| `next_step` | `set_password` | `pay` |
| `set_password_link`, `expires_at` | Filled | Null |
| `checkout_link`, `order` | Null | Filled |
| `email_sent` | Set-password email | Payment email |

1. `set_password`: open `set_password_link`, as before.
2. `pay`: open `checkout_link`, `/checkout#token=...`. **This is a new page**, see [billing](2026-12-25-billing-initial.md).
3. After a paid plan, the link to set a password is emailed when a platform admin confirms the payment.

| Status | New meaning |
|---|---|
| 400 | The plan is not available. Load `GET /plans` again |
| 409 | Also when this email already registered and paid, or reported a payment. Show `message` |

## Invite: `POST /api/v1/platform/organisations/invite`

New optional `plan`. Without it, the company gets the Free plan.

```json
{"plan_code": "growth", "terms": "pay_later", "due_on": "2027-01-15"}
```

| `terms` | Also send | Credits start |
|---|---|---|
| `customer_pays` (default) | – | After the payment |
| `already_paid` | `payment`: `method`, `reference`, `paid_on`, optional `amount_minor`, `note` | When the owner sets a password |
| `pay_later` | `due_on`, today or later | When the owner sets a password; blocked when overdue |
| `complimentary` | `reason` | When the owner sets a password |

The same object works in `POST /platform/organisations/{id}/plan`, for organisations that exist. Its answer has `email_sent`: null when the owner already has a login.

## New: users

| API | Does |
|---|---|
| `GET /platform/users` | List. Filters: `status` (`active`, `inactive`), `organisation_id`, `search`, `page`, `page_size` |
| `GET /platform/users/{id}` | One user, with `roles` and `locked_until` |
| `POST /platform/users/{id}/activate` | They can log in again |
| `POST /platform/users/{id}/deactivate` | Logs them out everywhere. 409 for your own account |
| `POST /platform/users/{id}/send-password-reset` | Emails a link. 503 when it was not sent; at most one a minute |

`organisation` is null for platform admins. Ask for confirmation before you deactivate an owner: `organisation.is_owner`.

## New: overview and audit log

- `GET /platform/overview`: organisations by status, users, revenue, credits sold and used, `payments_to_check`, open and overdue orders. Money is in paise.
- `GET /platform/audit-events`: who changed what. Filters: `organisation_id`, `action` (start of the name, such as `payment`), `actor_id`, `entity_id`. `before` and `after` are free objects: show them as a list of names and values.

## Changed answers

- `plan` in `GET /organisation` and `GET /platform/organisations/{id}` is now `code`, `name`, `description`, `price_minor`, `currency`, `included_credits`, `valid_days`. **`limits` is gone.** It is null when no credits are running.
- `GET /platform/organisations/{id}` has the new field `credits_left`.
- `interview_limit_reached` at the start of an interview now means that no credits are left. The code and message stay the same.

## Rollout

Run the migration and the seed script before this version starts. The landing page needs the plans of `GET /plans`, 90 days instead of 30, and no text about approval.
