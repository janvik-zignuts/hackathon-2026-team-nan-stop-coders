# Project rules

Load the `frontend-architecture` skill in `.claude/skills/` before any frontend work. It is the standard for this project. Copy `src/features/auth/` as the pattern for a new feature.

**Frontend repo only.** The backend is a separate repository with its own agent. This repo only integrates with its HTTP API — never add backend code here: no database models or migrations, no server-side business logic, and no Next.js Route Handlers (`app/api/**/route.ts`) standing in for a real endpoint. If a task needs a backend change (a new endpoint, a field, a status code), say so instead of building it here. The integration surface is: `src/lib/api/client.ts` (the fetch wrapper), `src/lib/api/urls.ts` (endpoint paths), and each feature's `api/` folder (service, queries, hooks).

This starter is smaller than the skill describes. Until a task needs more:

- **API client:** `src/lib/api/client.ts` is a small typed `fetch` client. When the backend publishes an OpenAPI schema, replace it with the `openapi-fetch` client in the skill's `data-fetching.md`.
- **Endpoint paths:** every route a service calls is a constant in `src/lib/api/urls.ts`, grouped by feature (e.g. `urls.AUTH.LOGIN`, `urls.USERS.BY_ID(id)`). When a new feature or integration adds routes, add its group there instead of inlining path strings in `*Service.ts`.
- **Not installed:** `openapi-fetch`, `openapi-typescript`, `server-only` and the test tools. Install one when the first feature needs it.
- **Design:** `design.md` (repo root) is the agreed design reference. Read it before any UI or styling work; use its colours, typography, spacing, radii and accessibility rules. `src/styles/globals.css` maps the design tokens onto the shadcn CSS variables: extend it there instead of creating a second token system, and never put raw hex values in components.
- **Access control:** permissions, roles and route rules live in `src/lib/rbac/` and the session in `src/lib/auth/`. Put protected pages in `src/app/(protected)/` and add a rule to `src/lib/rbac/routes.ts`, or access is refused. Never compare role names in a component: use `usePermissions()` or `<Can>`. See "Access control" in `README.md`.
- **API mock:** until the backend has an endpoint, add a handler to `src/mocks/mockFetch.ts`. Only `src/lib/api/client.ts` and the login pages (pre-filled test account) may import from `src/mocks/`, always behind the `NEXT_PUBLIC_API_MOCKING` check.
- **Errors:** `src/app/error.tsx` (segment boundary), `src/app/global-error.tsx` (root layout, defines its own `html`/`body`) and `src/app/not-found.tsx` handle uncaught exceptions and unmatched routes. A new route group that needs its own fallback gets its own `error.tsx`, same shape as the root one. Expected errors (failed requests, validation) stay out of these — model them as query/mutation `error` state or server-action return values, per `data-fetching.md`/`forms.md`.
- **Toasts:** `<Toaster />` (from `src/components/ui/sonner.tsx`) and `<TooltipProvider>` are mounted once in `src/providers/appProviders.tsx`. Call `toast(...)` from `"sonner"` in a mutation's `onSuccess`/`onError` callback for user-facing feedback — never inside the query/mutation hook itself (see `data-fetching.md`'s "Using hooks").

<!-- BEGIN:nextjs-agent-rules -->

## This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` (resolved from this file's directory; in monorepos the `next` package may not be visible from the repo root) before writing any code. Heed deprecation notices.

This block is written and re-added by `next dev` — verify at `node_modules/next/dist/server/lib/generate-agent-files.js`. Removing it from a diff only re-creates the uncommitted change; committing it with your work keeps the tree clean.

<!-- END:nextjs-agent-rules -->

<!-- BEGIN:nextjs-agent-upgrade -->

## Next.js upgrade reminders

Upgrade reminders emitted by this project's installed Next.js CLI during `next dev` or `next build` are part of the `experimental.agentUpgrade` workflow. Follow these reminders' instructions while respecting user instructions declining upgrades.

<!-- END:nextjs-agent-upgrade -->
