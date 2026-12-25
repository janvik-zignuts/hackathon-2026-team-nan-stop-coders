# Next.js Starter

Next.js, TypeScript, Tailwind CSS, shadcn/ui, TanStack Query, React Hook Form and Zod.

## Start

```bash
npm install
cp .env.example .env.local
npm run dev
```

`.env.example` switches on a mock API, so the app runs without a backend. See "Access control" for the test accounts.
To use a real backend, set `API_ORIGIN` in `.env.local`, remove `NEXT_PUBLIC_API_MOCKING`, then restart.

## Folder structure

```text
.claude/                          frontend-architecture skill for Claude Code
src/
├── app/                          routes only
│   ├── (auth)/login/             organisation login
│   ├── (auth)/admin/login/       super admin login
│   ├── (protected)/              every page behind a login; the super admin's are in admin/
│   ├── invite/[token]/page.tsx   public entry for candidates
│   ├── not-authorized/page.tsx
│   ├── layout.tsx
│   └── page.tsx                  opens the login page for now
├── components/
│   ├── ui/                       shadcn/ui components
│   ├── layout/                   app shell
│   └── form/                     form fields shared by every form
├── features/                     one folder for each module
│   └── auth/
│       ├── api/
│       │   ├── authService.ts    API calls
│       │   └── hooks/useLogin.ts one hook for each API action
│       ├── components/loginForm.tsx
│       └── schema.ts             form validation
├── lib/
│   ├── api/                      API client and errors
│   ├── auth/                     session query and useAuth
│   ├── rbac/                     permissions, roles, route rules, guards
│   ├── forms/                    shows API errors on form fields
│   └── queryClient.ts
├── mocks/                        mock API: accounts, role permissions, handlers
├── providers/                    app-wide providers
├── proxy.ts                      sends signed-out visitors to login
└── styles/globals.css            design tokens
```

Create `lib/hooks/` when you first need a shared hook.

Files and folders are camelCase. shadcn files, Next.js files and URL folders keep their own names.

## Access control

The API returns the user's role and permissions in the session. The frontend checks permissions such as `jobs:create`, not role names, so a role can change without a frontend release.

| Level  | Where                                 | Example                                               |
| ------ | ------------------------------------- | ----------------------------------------------------- |
| Module | `lib/rbac/permissions.ts`             | `canAccessModule('jobs')`                             |
| Role   | the role's permissions, from the API  | `hasRole('org_admin')`                                |
| Route  | `ROUTE_RULES` in `lib/rbac/routes.ts` | `{ path: '/jobs/new', permissions: ['jobs:create'] }` |

| Need                                 | Use                                                                  |
| ------------------------------------ | -------------------------------------------------------------------- |
| The signed-in user                   | `useAuth()`                                                          |
| A check in code                      | `usePermissions()`: `can`, `canAccessModule`, `hasRole`, `canAccess` |
| Hide part of a page                  | `<Can permissions={['users:create']}>`                               |
| Protect a page or layout             | `<RouteGuard>`, with an optional extra `rule`                        |
| Send signed-in users away from login | `<GuestGuard>`                                                       |

These checks decide what the interface shows. They are not security: the API must check every request.

### Add a protected page

1. Create it in `app/(protected)/`, or in `app/(protected)/admin/` for the super admin, so its address starts with `/admin`.
2. Add its rule to `ROUTE_RULES`. Without a rule, access is refused.
3. Add it to `NAV_ITEMS` in the same file if it belongs in the menu. The menu hides pages the user cannot open.

A new module or action goes in `MODULES` first, and in `mocks/data/roles.ts` for the roles that have it.

### Test accounts

The shared password is `MOCK_PASSWORD` in `src/mocks/data/accounts.ts`. The login forms start pre-filled with the super admin or the Acme organisation admin; change the email to try another role. Changes to mock data last until the page is reloaded.

| Login          | Email                    | Role                                       |
| -------------- | ------------------------ | ------------------------------------------ |
| `/admin/login` | `superadmin@verviq.test` | Super admin (the only one)                 |
| `/login`       | `admin@acme.test`        | Organisation admin                         |
| `/login`       | `recruiter@acme.test`    | Recruiter                                  |
| `/login`       | `reviewer@acme.test`     | Reviewer                                   |
| `/login`       | `member@acme.test`       | Team member                                |
| `/login`       | `admin@globex.test`      | Organisation admin of another organisation |

### Candidates

Candidates have no account or role. They open `/invite/<token>` from their invitation, and that token is their only credential. The page is public, so it has no rule in `ROUTE_RULES`; the API checks the token on every request.

| Mock link               | Shows                    |
| ----------------------- | ------------------------ |
| `/invite/demo-valid`    | A valid invitation       |
| `/invite/demo-expired`  | An expired link          |
| `/invite/anything-else` | A link that is not valid |

Real tokens must be long and random. Build the interview room under `app/invite/[token]/`.

### Connect the real backend

The mock answers inside `lib/api/client.ts`, in the backend's `{ status_code, message, data }` format, so services, hooks and guards stay the same.

1. The backend provides `POST /auth/login` (`email`, `password`, `account_type`), `POST /auth/logout` and `GET /auth/me`. Login and `me` return the `Session` in `lib/auth/types.ts`; `me` answers 401 when signed out.
2. It sets an `HttpOnly` session cookie named as in `lib/auth/constants.ts`, and clears it when the session is no longer valid.
3. It provides `GET /invites/{token}`, which returns the `Invite` in `features/invites/types.ts`, 404 for an unknown token and 410 for an expired one.
4. Remove `NEXT_PUBLIC_API_MOCKING`, set `API_ORIGIN` and rebuild. Delete `src/mocks/`, its branch in `client.ts` and `defaultValues` in the two login pages when nothing uses them.

## Claude Code skill

The team's frontend rules are in `.claude/skills/frontend-architecture`. Claude Code finds them when you open it in this folder. Type `/frontend-architecture` to check. `.claude` is a hidden folder: press Ctrl+H on Linux to see it.

If you move this app into a monorepo such as `apps/web`, move `.claude` to the repository root and change `src/**` to `apps/web/src/**` in `.claude/rules/frontend.md`.

## Add an API call

1. Add a function to the feature's service.
2. Add a hook for it in `api/hooks`.
3. Use the hook in a component.

## Add a shadcn component

```bash
npx shadcn@latest add select
```

## Images

Add image hosts to `images.remotePatterns` in `next.config.ts`.
