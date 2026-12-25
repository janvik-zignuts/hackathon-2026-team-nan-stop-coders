# Organisations, team and platform admin: change 05

- **Date:** 2026-12-26
- **Status:** written on `feat/editable-built-in-roles`; not merged or deployed; static checks only, no endpoint was called
- **Adds to:** [change 04](2026-12-25-organisations-change-04.md)
- **Breaking changes:** yes. `POST /organisation/transfer-ownership` is removed, and people can no longer change their own access

## Who can change what

| Who | Can change | Cannot change |
|---|---|---|
| Platform admin | The owner's name, email, phone and account status, and who the owner is | |
| Owner | Every role, and the access of everyone else | Their own access |
| Others with the permission | Roles they do not have, and members and roles with no more access than their own | Themselves and the owner |

Everyone can still change their own name (`PATCH /auth/me`) and password.

## The owner has full access

The owner now has every permission of the modules that are on for the organisation, whatever their roles say. `permissions` in `GET /auth/me` already contains them. `roles` can be empty for an owner, so show "Owner" from `is_owner`, not from a role.

`can_give` in `GET /team/access-options` is always true for the owner.

## Built-in roles can be changed and deleted

Organisation admin, Recruiter, Interviewer and Viewer now work like custom roles. `is_system: true` is only a label: show a "Built-in" badge, and the same actions as for a custom role.

Every organisation has its own copy. A change or deletion never reaches another organisation, and a new organisation always starts with the original four. A deleted built-in role does not come back.

| API | Body | Permission |
|---|---|---|
| `PATCH /team/roles/{id}` | `name`, `description` | `team.manage_roles` |
| `PUT /team/roles/{id}/permissions` | `permissions`: the full list, at least one | `team.manage_roles` |
| `DELETE /team/roles/{id}` | none | `team.manage_roles` |

- Unless `is_owner` is true, hide the permission editor for roles the person has: compare with `roles` in `GET /auth/me`.
- A role that only the owner has can be deleted. `member_count` counts the owner, so do not disable the delete button because of it. Show the `message` of a 409 instead.
- Before deleting a role, move its members with `PUT /team/members/{id}/roles`, and cancel its open invites.

## Your own row in the member list

Hide the role, module, status and remove actions on the person's own row. The API refuses them, also for people who want to leave.

## New for the platform admin: edit the owner

`PATCH /api/v1/platform/organisations/{id}/owner`, with any of `name`, `email`, `phone`. None can be null. Returns the organisation, like `GET /platform/organisations/{id}`.

```json
{"email": "new.owner@example.com"}
```

- A new email is the new login. The owner is logged out everywhere, and open password reset links stop working. The password stays the same.
- **No email is sent.** Ask for confirmation, and tell the admin to inform the owner.
- An `invited` organisation has no owner account yet: 409. Hide the action while `owner` is null.

Ownership moves only with `POST /platform/organisations/{id}/transfer-ownership`. The old owner keeps their roles. An owner without any role has no access after a transfer until the new owner gives them one.

## Errors

| Status | When |
|---|---|
| 400 | Unknown permission |
| 403 | Changing yourself, a role you have, or a member or role with more access than yours; or giving a permission you do not have |
| 404 | Not found in this organisation |
| 409 | The member is the owner; the role name or email is in use; a member or open invite uses the role; or the owner has not joined yet |

Show `message` for 403 and 409.
