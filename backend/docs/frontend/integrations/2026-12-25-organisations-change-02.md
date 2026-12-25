# Organisations, team and platform admin: change 02

- **Date:** 2026-12-25
- **Status:** implemented on `feat/api-auth`; not deployed yet; checked by reading the code only, not run
- **Adds to:** [change 01](2026-12-25-organisations-change-01.md)
- **Breaking changes:** none in requests or answers. Some member changes that worked before now give 403.

## Members with more access are protected

| API | Before | Now |
|---|---|---|
| `PATCH /team/members/{id}` | Anyone with `team.update` could deactivate any member except the owner | 403 if the member has access that you do not have |
| `DELETE /team/members/{id}` | The same, for removing | The same |
| `PUT /team/members/{id}/modules` | The same, for switching modules off | The same |
| `PUT /team/members/{id}/roles` | Anyone with `team.manage_roles` could take a role away | The same |

- For example, a custom role with `team.update` can no longer remove an organisation admin.
- Two people with the same access can still change each other. The owner is still protected with 409.
- The message is "You cannot change a member who has more access than you." Show it to the user.

## The Recruiter role has more permissions

New: `campaigns.delete`, `candidates.delete`, `templates.delete`, `templates.approve` and `settings.read`. A recruiter can therefore open Settings, but not save changes there, and still has no access to Team.

Build the menu and buttons from `permissions` in `GET /auth/me`, not from the role. This applies to organisations created after this change: the starter roles of existing ones are not updated.
