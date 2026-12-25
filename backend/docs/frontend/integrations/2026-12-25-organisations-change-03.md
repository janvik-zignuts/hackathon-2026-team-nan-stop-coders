# Organisations, team and platform admin: change 03

- **Date:** 2026-12-25
- **Status:** written on `feat/api-org-onboarding`; not merged or deployed; checked by reading the code only, not run
- **Adds to:** [change 02](2026-12-25-organisations-change-02.md)
- **Breaking changes:** yes. The register and invite requests have a new shape, and approve and reject are gone.

## What changed

- The platform admin no longer approves or rejects companies.
- Company details and admin details are sent separately, both when a company registers and when Verviq invites one.
- The admin sets a password through a link in both cases. The organisation is active as soon as that is done.
- Every new organisation is on the free plan, which allows interviews with 2 candidates in total.
- The platform admin can edit and delete any organisation.

## Register: `POST /api/v1/organisations/register`

Public. There is no `password` any more.

```json
{
  "organisation": {
    "name": "Example Labs",
    "email": "contact@example.com",
    "phone": "+91 98765 43210",
    "industry": "Software",
    "website": "example.com"
  },
  "admin": {
    "name": "Asha Example",
    "email": "asha@example.com",
    "phone": "+91 98765 43211"
  }
}
```

`industry` and `website` are optional; everything else is required. Answer, 201:

```json
{
  "status_code": 201,
  "message": "Your organisation is registered. Set your password to continue.",
  "data": {
    "set_password_link": "https://app.example.com/join#token=...",
    "expires_at": "2027-01-01T10:00:00Z",
    "email_sent": true
  }
}
```

1. Send the person to `set_password_link` at once. It is the existing `/join` page.
2. The same link is also emailed to the admin, for later. It lasts 7 days and works once.
3. If they never set a password, they can register again with the same admin email. That replaces the first registration, and its old link stops working.

| Status | Meaning |
|---|---|
| 409 | The admin email already belongs to an organisation, or Verviq already invited it. Show `message` at the admin email |
| 422 | Validation failed. Fields are named like `body.admin.email` |
| 503 | The seed script has not run |

## Set the password: the `/join` page

- `POST /invites/preview` also returns `name`: the admin's name, or null for a team invite.
- `POST /invites/accept` needs `name` only for a new account whose preview has no `name`. Fill the field with the name, or hide it.
- `has_account` works as before: true means that the person enters their existing password.
- Show "Set your password" when `is_owner` is true and `has_account` is false.

## Platform admin

| API | Change |
|---|---|
| `POST /platform/organisations/invite` | Body is `organisation`, `admin` (both as above) and `modules`. `organisation_name` and `owner_email` are gone. Only the admin email gets the link |
| `PATCH /platform/organisations/{id}` | New. Send any of `name`, `industry`, `website`, `email`, `phone`. Null clears `website`, `email` and `phone`. Returns the organisation |
| `DELETE /platform/organisations/{id}` | Works in every status. Logs everyone out and cancels open invites. It cannot be undone, so ask for confirmation |
| `PUT /platform/organisations/{id}/modules` | Works in every status |
| `POST /platform/organisations/{id}/approve` | Removed |
| `POST /platform/organisations/{id}/reject` | Removed |

- `status` is now only `invited`, `active` or `inactive`. Remove the pending and rejected tabs, filters and labels.
- `invited` means that the admin has not set a password yet, for both ways of joining. `POST .../renew-invite` works for both.
- The detail answer has the new fields `email`, `plan`, `invited_name` and `invited_phone`. `owner` has the new field `phone`.
- After a delete, people keep their account. The same email can register or be invited again, with the existing password.

## My organisation

- `GET /organisation` also returns `email` and `plan`. `PATCH /organisation` also accepts `email`.
- `plan` is `{"code": "free", "name": "Free", "limits": {"interviews": 2}}`. A key missing from `limits` means no limit.

## Interview limit

`POST /candidate/steps/{step_id}/attempts` can answer 409 with the new `data.reason` `interview_limit_reached`. Show `message` to the candidate.

- It counts candidates who started an interview, in total and not per month. Another try of the same candidate is free.
- Deleting a candidate does not give an interview back.
- The team is not warned yet when they invite more candidates than the plan allows.

## Existing organisations

The migration makes waiting organisations active with every module on, and rejected ones inactive. The seed script puts every organisation without a plan on the free plan, so the interview limit applies to them too.
