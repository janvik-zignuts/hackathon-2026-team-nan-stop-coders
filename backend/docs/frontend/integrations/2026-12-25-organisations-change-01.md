# Organisations, team and platform admin: change 01

- **Date:** 2026-12-25
- **Status:** implemented on `feat/api-auth`; not deployed yet; APIs tested on 2026-12-25, but not real emails or the frontend
- **Adds to:** [initial note](2026-12-25-organisations-initial.md)
- **Breaking changes:** none

## Company website and phone number

| API | Change |
|---|---|
| `POST /organisations/register` | New optional `website` and `phone` |
| `POST /platform/organisations/invite` | New optional `website` and `phone` |
| `GET` and `PATCH /organisation` | New `website` and `phone`. In `PATCH`, `null` or an empty text clears them |
| `GET /platform/organisations/{id}` | New `website` and `phone`, `null` when unknown |

- `website` has at most 200 characters. `example.com` is saved as `https://example.com`.
- `phone` has at most 40 characters: digits, spaces, `+` at the start, and `( ) . -`.
- The register form does not ask for modules. The platform admin picks them when approving.

## Invites are sent by email

This applies to `POST /team/invites`, `POST /team/invites/{id}/renew`, `POST /platform/organisations/invite` and `POST /platform/organisations/{id}/renew-invite`.

- The answer still has `invite_link`, shown only once, and now also `email_sent`.
- When `email_sent` is false, the invite is still valid. Show `message`, which asks the admin to copy the link or renew it.
- These calls wait for the email service, for up to about 8 seconds. Show a loading state.

## Remove a request or an invited company

`DELETE /platform/organisations/{id}` (`remove_organisation`), platform admin only, returns `{}`.

- Works for `pending`, `rejected` and `invited`. Any other status gives 409.
- It also removes the account that sent the request, or cancels the owner invite, so the email can register or be invited again.
- It cannot be undone, and a removed request cannot be approved later. Ask for confirmation first.
