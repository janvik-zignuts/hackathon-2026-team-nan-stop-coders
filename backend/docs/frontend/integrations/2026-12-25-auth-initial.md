# Login and sessions: initial note

- **Date:** 2026-12-25
- **Status:** implemented on `feat/api-auth`; not deployed yet; APIs tested on 2026-12-25, but not real emails or the frontend
- **Base path:** `<API_ORIGIN>/api/v1`
- **OpenAPI tag:** `auth`

## How it works

Login sets two HttpOnly cookies. JavaScript cannot read them, and the browser sends them by itself.

| Cookie | Holds | Path | Lasts |
|---|---|---|---|
| `verviq_access` | access token | `/api/v1` | 15 minutes |
| `verviq_session` | refresh token | `/` | until the login ends, 7 days after logging in |

`verviq_session` has the path `/` so that `proxy.ts` can check that it exists.

**When any API returns 401:** call `POST /auth/refresh` once, then repeat the call. If the refresh also returns 401, the cookies are cleared: send the user to login. Share one refresh between calls that fail at the same time.

**Writes** (`POST`, `PUT`, `PATCH`, `DELETE`) need an `Origin` header that matches `FRONTEND_URL` or `CORS_ORIGINS`, otherwise 403. Browsers send it by themselves. To send writes from Swagger or another tool on a local machine, add its address to `CORS_ORIGINS` or set the header.

**Organisation:** the backend finds it from the logged-in person. The frontend never sends an organisation ID.

## Endpoints

| Method and path | Operation ID | Who | Body | `data` |
|---|---|---|---|---|
| `POST /auth/login` | `login` | Public | `email`, `password` | Current user |
| `POST /auth/refresh` | `refresh_session` | Public, uses the refresh cookie | none | `{}` |
| `POST /auth/logout` | `logout` | Logged in | none | `{}` |
| `POST /auth/logout-all` | `logout_all` | Logged in | none | `{}` |
| `POST /auth/change-password` | `change_password` | Logged in and active | `current_password`, `new_password` | `{}` |
| `GET /auth/me` | `get_current_user` | Logged in and active | none | Current user |

All body fields are required. `email` has at most 200 characters, in any letter case. A new password has 8 to 128 characters.

### Current user

```json
{
  "status_code": 200,
  "message": "Current user fetched successfully.",
  "data": {
    "user": {
      "id": "550e8400-e29b-41d4-a716-446655440000",
      "name": "Asha Example",
      "email": "asha@example.com",
      "is_platform_admin": false
    },
    "organisation": {"id": "6fa459ea-ee8a-4ca4-894e-db77e160355e", "name": "Example Ltd"},
    "is_owner": false,
    "roles": [{"id": "16fd2706-8baf-433b-82eb-8c7fada847da", "code": "recruiter", "name": "Recruiter"}],
    "modules": [{"code": "campaigns", "name": "Jobs"}],
    "permissions": ["campaigns.create", "campaigns.read"]
  }
}
```

- For a platform admin, `organisation` is `null`, and `roles`, `modules` and `permissions` are empty.
- `roles[].code` is `null` for a custom role.
- `modules` is in menu order, and lists only modules where the person can do something.

## Errors

Every error has the same wrapper. `message` can be shown to the user.

```json
{"status_code": 403, "message": "Your organisation is waiting for approval.", "data": {}}
```

| Status | When | What the frontend does |
|---|---|---|
| 400 | Wrong current password | Show it on the field |
| 401 | Wrong email or password (login) | Show the message; do not refresh |
| 401 | Not logged in, or the session ended | Refresh once, then go to login |
| 403 | Account or organisation not active or waiting for approval; no permission; wrong origin | Show the message; do not refresh |
| 422 | Validation failed: `data.errors[]` has `field` (such as `body.email`) and `error` | Show it on the fields |
| 423 | Five wrong passwords in a row; locked for 15 minutes | Show the message |

## Frontend changes needed

These compare with `feat/hr-rbac-setup-fe`:

1. **Refresh:** add the refresh-and-repeat step to `src/lib/api/client.ts`. Leave out `/auth/login` and `/auth/refresh`.
2. **Session type:** `account_type` becomes `user.is_platform_admin`. The single `role` becomes the list `roles`, and `is_owner` and `modules` are new.
3. **Permission names:** the backend uses `campaigns.read`, not `jobs:read`. The team module is `team`, not `users`.
4. **Role codes:** the starter roles are `organisation_admin` and `recruiter`. `reviewer` and `team_member` do not exist in the backend.
5. **`account_type` in the login body** is ignored. After login, use `user.is_platform_admin` to choose the start page.

## Protecting other modules

```python
from src.auth.dependencies import require_permission
from src.auth.service import AuthContext

CanReadTeam = Annotated[AuthContext, Depends(require_permission("team.read"))]
```

It checks the session, person, membership, organisation, module and role. The query must still filter by `context.organisation.id`, so that another organisation's record gives 404. Platform APIs use `PlatformAdmin` from the same file.

## Environment variables

`SECRET_KEY`, `JWT_ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES`, `REFRESH_TOKEN_EXPIRE_DAYS`, `COOKIE_SECURE`, `FRONTEND_URL`, `CORS_ORIGINS`

## Known limits

- There is no forgotten-password flow yet.
- The APIs were tested on 2026-12-25. Real emails, simultaneous requests and the frontend were not.
