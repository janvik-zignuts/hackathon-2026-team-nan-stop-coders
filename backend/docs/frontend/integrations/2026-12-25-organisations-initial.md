# Organisations, team and platform admin: initial note

- **Date:** 2026-12-25
- **Status:** implemented on `feat/api-auth`; not deployed yet; APIs tested on 2026-12-25, but not real emails or the frontend
- **Base path:** `<API_ORIGIN>/api/v1`
- **OpenAPI tags:** `joining`, `team`, `organisation`, `platform`. The exact fields of every request and answer are in `/docs`.
- **Login, cookies, refresh and the `Origin` rule:** see the [login note](2026-12-25-auth-initial.md)

## Rules for all of these APIs

- The backend finds the organisation from the logged-in person. Never send an organisation ID, except in the platform APIs.
- A record of another organisation gives 404, the same as a missing one.
- Modules and permissions are sent as codes (`campaigns`, `campaigns.read`). Members, roles and invites use IDs.
- `PUT` replaces the full list. `PATCH` changes only the fields that you send, and `null` is refused except for a role's `description`.
- Lists take `page` (from 1) and `page_size` (1 to 100, default 20), and return `items`, `total`, `page` and `page_size`.
- Access changes work on the person's next request. After a 403, call `GET /auth/me` again to update the menu.

## Joining (public)

| Method and path | Body | `data` |
|---|---|---|
| `POST /organisations/register` | `name`, `email`, `password`, `organisation_name`, optional `industry` | `{}` (201) |
| `POST /invites/preview` | `token` | Invite details |
| `POST /invites/accept` | `token`, `password`, and `name` for a new account | `{}` |

**Invite page:** links look like `<FRONTEND_URL>/join#token=<token>`. The frontend needs a public page at `/join`:

1. Read the token from `window.location.hash`. Browsers never send this part to a server, so it stays out of logs.
2. Call `/invites/preview`. If `has_account` is true, ask for the existing password. Otherwise ask for a name and a new password.
3. Call `/invites/accept`, then send the person to login. Accepting does not log them in.

```json
{
  "status_code": 200,
  "message": "This invite is valid.",
  "data": {
    "organisation_name": "Example Ltd",
    "email": "asha@example.com",
    "role_name": "Recruiter",
    "is_owner": false,
    "has_account": false,
    "expires_at": "2027-01-01T10:00:00Z"
  }
}
```

`/invite/[token]` on `feat/hr-rbac-setup-fe` is the candidate page, which is a different feature.

## Team

`{id}` of a member is the `id` from `GET /team/members`, not the `user_id`.

| Method and path | Permission | Body or filters |
|---|---|---|
| `GET /team/members` | `team.read` | `search`, `status` (`active`, `inactive`) |
| `PATCH /team/members/{id}` | `team.update` | `status`: `active` or `inactive` |
| `DELETE /team/members/{id}` | `team.update` | none |
| `PUT /team/members/{id}/modules` | `team.update` | `disabled_modules`: every module to keep off |
| `PUT /team/members/{id}/roles` | `team.manage_roles` | `role_ids`: at least one |
| `GET /team/invites` | `team.read` | `status` (`pending`, `accepted`, `cancelled`, `expired`) |
| `POST /team/invites` | `team.invite` | `email`, `role_id`, optional `disabled_modules` |
| `POST /team/invites/{id}/renew` | `team.invite` | none |
| `DELETE /team/invites/{id}` | `team.invite` | none |
| `GET /team/roles` | `team.read` | none |
| `GET /team/access-options` | `team.read` | none |
| `POST /team/roles` | `team.manage_roles` | `name`, `permissions`, optional `description` |
| `PATCH /team/roles/{id}` | `team.manage_roles` | `name`, `description` |
| `PUT /team/roles/{id}/permissions` | `team.manage_roles` | `permissions`: the full list |
| `DELETE /team/roles/{id}` | `team.manage_roles` | none |

- **Invite link:** creating or renewing returns `invite_link` once. Show it with a copy button, because it cannot be read again. No email is sent.
- **Invite form:** get the modules from `/team/access-options` and what each role allows from `/team/roles`.
- **Role form:** disable the actions where `can_give` is false.
- **Owner:** hide the change and remove actions when `is_owner` is true.

## Organisation

| Method and path | Who | Body |
|---|---|---|
| `GET /organisation` | `settings.read` | none |
| `PATCH /organisation` | `settings.update` | `name`, `industry`, `brand_colour` (`#1A73E8` or empty), `timezone`, `locale` |
| `POST /organisation/transfer-ownership` | Owner | `member_id` |

After a transfer, call `GET /auth/me` again: `is_owner` is now false.

## Platform admin

| Method and path | Allowed status | Body or filters |
|---|---|---|
| `GET /platform/organisations` | any | `status`, `search` |
| `GET /platform/organisations/{id}` | any | none |
| `POST /platform/organisations/invite` | new | `organisation_name`, `owner_email`, `modules`, optional `industry` |
| `POST /platform/organisations/{id}/approve` | `pending`, `rejected` | `modules` |
| `POST /platform/organisations/{id}/reject` | `pending` | `reason` |
| `POST /platform/organisations/{id}/activate` | `inactive` | none |
| `POST /platform/organisations/{id}/deactivate` | `active` | `reason`, which may be left out of the object: send at least `{}` |
| `POST /platform/organisations/{id}/renew-invite` | `invited` | none |
| `POST /platform/organisations/{id}/transfer-ownership` | `active`, `inactive` | `member_id` |
| `PUT /platform/organisations/{id}/modules` | `active`, `inactive`, `invited` | `modules`: the full list to switch on |

The core modules `dashboard`, `team` and `settings` are always on.

## Errors

The wrapper is the same as in the login note. Show `message` to the user.

| Status | When |
|---|---|
| 400 | Unknown module, permission or role; missing name; wrong existing password |
| 403 | No permission, or the change would give access that the person does not have |
| 404 | Not found, or an invite link that is not valid or was already used |
| 409 | Already in an organisation, already invited, owner protected, role in use, starter role, name in use, or not possible in this status |
| 410 | The invite link has expired |
| 423 | Too many wrong passwords while accepting an invite |
| 503 | `python -m scripts.seed` has not been run |

## Known limits

- No emails are sent; links are copied by hand.
- Nothing limits repeated sign-ups from one address.
- A person removed from an organisation can join another by invite, but cannot register a new company with the same email.
- Starter roles are filled when an organisation is created. Permissions added to the seed script later are not added to existing organisations.
- The APIs were tested on 2026-12-25. Real emails, simultaneous requests and the frontend were not.
