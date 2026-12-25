# Next.js Starter

Next.js, TypeScript, Tailwind CSS, shadcn/ui, TanStack Query, React Hook Form and Zod.

## Start

```bash
npm install
cp .env.example .env.local
npm run dev
```

`.env.example` points at the deployed backend.

## Folder structure

```text
.claude/                          frontend-architecture skill for Claude Code
src/
├── app/                          routes only
│   ├── (auth)/login/             organisation login
│   ├── (auth)/admin/login/       super admin login
│   ├── (auth)/register/          a new organisation registers
│   ├── (protected)/              every page behind a login; the super admin's are in admin/
│   ├── join/page.tsx             public entry for invited owners and team members
│   ├── invite/[token]/page.tsx   public entry for candidates
│   ├── not-authorized/page.tsx
│   ├── layout.tsx
│   └── page.tsx                  landing page
├── components/
│   ├── ui/                       shadcn/ui components
│   ├── layout/                   app shell
│   ├── form/                     form fields shared by every form
│   └── logo.tsx, note.tsx, …     other shared components
├── constants/demo/               sample data for the organisation panel until its API is ready; see its README
├── features/                     one folder for each module
│   └── auth/
│       ├── api/
│       │   ├── authService.ts    API calls
│       │   └── hooks/useLogin.ts one hook for each API action
│       ├── components/           authLayout.tsx, loginForm.tsx, registerForm.tsx, joinForm.tsx
│       ├── schema.ts             form validation
│       └── types.ts              API answers used only here
├── lib/
│   ├── api/                      API client and errors
│   ├── auth/                     session query and useAuth
│   ├── rbac/                     permissions, roles, route rules, guards
│   ├── forms/                    shows API errors on form fields
│   ├── demo/                     answers a service with sample data; goes away with constants/demo
│   ├── hooks/                    hooks shared by features
│   └── queryClient.ts
├── providers/                    app-wide providers, including smooth scrolling (Lenis)
├── proxy.ts                      sends signed-out visitors to login
└── styles/globals.css            design tokens
```

Files and folders are camelCase. shadcn files, Next.js files and URL folders keep their own names.

## Access control

The API returns the user's modules, roles and permissions in the session. The frontend checks permissions such as `campaigns.create`, not role names, so a role can change without a frontend release. An organisation can also create its own roles. Names are the backend's: positions are the module `campaigns` (and `features/jobs` in the code), and users are `team`.

The super admin has no modules, roles or permissions. Pages under `/admin` check only the account type.

| Level  | Where                                 | Example                                                    |
| ------ | ------------------------------------- | ---------------------------------------------------------- |
| Module | `lib/rbac/permissions.ts`             | `canAccessModule('campaigns')`                             |
| Role   | the role's permissions, from the API  | `hasRole('organisation_admin')`                            |
| Route  | `ROUTE_RULES` in `lib/rbac/routes.ts` | `{ path: '/positions/new', permissions: ['campaigns.create'] }` |

| Need                                 | Use                                                                  |
| ------------------------------------ | -------------------------------------------------------------------- |
| The signed-in user                   | `useAuth()`                                                          |
| A check in code                      | `usePermissions()`: `can`, `canAccessModule`, `hasRole`, `canAccess` |
| Hide part of a page                  | `<Can permissions={['team.invite']}>`                                |
| Protect a page or layout             | `<RouteGuard>`, with an optional extra `rule`                        |
| Send signed-in users away from login | `<GuestGuard>`                                                       |

These checks decide what the interface shows. They are not security: the API must check every request.

### Add a protected page

1. Create it in `app/(protected)/`, or in `app/(protected)/admin/` for the super admin, so its address starts with `/admin`.
2. Add its rule to `ROUTE_RULES`. Without a rule, access is refused.
3. Add it to `NAV_ITEMS` in the same file if it belongs in the menu. The menu hides pages the user cannot open.

A new module or action goes in `MODULES` first.

### Joining

There are two ways in. An organisation registers at `/register`, and its admin goes straight on to set a password; no approval is needed. Everyone else opens the link in their invite, `/join#token=<token>`. The token follows a `#`, so browsers never send it to a server.

A forgotten password starts at `/forgot-password`. The emailed link opens `/reset-password#token=<token>`; saving a new password logs out every device and does not log in. Both pages are public and outside the `(auth)` group.

Signed-in people change their name and password, or log out of all devices, at `/account` (`/admin/account` for the super admin).

A link works once.

### Candidates

Candidates have no account or role, and their links are not the ones above. They open `/invite/<token>` from their invitation, and that token is their only credential. The page is public, so it has no rule in `ROUTE_RULES`; the API checks the token on every request.

The backend has no `GET /invites/{token}` yet, so every candidate link shows as not valid.

Real tokens must be long and random. Build the interview room under `app/invite/[token]/`.

### The backend

1. Login and `me` return the `Session` in `lib/auth/types.ts`.
2. The backend keeps the login in two `HttpOnly` cookies: a short one for access and `verviq_session`, named in `lib/auth/constants.ts`. When the short one ends, `client.ts` calls `/auth/refresh` once and repeats the request.
3. Set `NEXT_PUBLIC_BACKEND_BASE_URL` and rebuild after changing it. The backend must allow the address the frontend runs on, or it refuses every request that changes data.

## Claude Code skill

The team's frontend rules are in `.claude/skills/frontend-architecture`. Claude Code finds them when you open it in this folder. Type `/frontend-architecture` to check. `.claude` is a hidden folder: press Ctrl+H on Linux to see it.

If you move this app into a monorepo such as `apps/web`, move `.claude` to the repository root and change `src/**` to `apps/web/src/**` in `.claude/rules/frontend.md`.

## Add an API call

1. Add a function to the feature's service.
2. Add a hook for it in `api/hooks`.
3. Use the hook in a component.

## Animation and smooth scrolling

- **Lenis** smooths wheel scrolling on every page. `src/providers/smoothScroll.tsx` mounts it once. Links such as `<a href="#plans">` scroll smoothly on their own, and dialogs, menus and tables keep their own scrolling. If a custom scroll area still misbehaves, add `data-lenis-prevent` to it.
- **GSAP** runs the scroll animation of the landing page, and only that page loads it. Add `data-reveal` or `data-motion="bob"` to an element; `src/features/landing/motion.ts` lists the motions.

The rules are in the skill: `.claude/skills/frontend-architecture/references/animation.md`.

## Add a shadcn component

```bash
npx shadcn@latest add select
```

## Images

Add image hosts to `images.remotePatterns` in `next.config.ts`.
