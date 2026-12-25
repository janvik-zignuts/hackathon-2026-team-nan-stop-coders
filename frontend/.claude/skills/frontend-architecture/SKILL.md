---
name: frontend-architecture
description: >-
  Frontend engineering standard for Next.js App Router, React and TypeScript.
  Use whenever creating, changing, reviewing, refactoring, optimizing or
  debugging UI code, even for small changes: pages, components, custom hooks,
  API services, TanStack Query queries and mutations, forms, filters and URL
  search params, client state, login and access control in the UI, styling,
  design system, animation with GSAP, smooth scrolling with Lenis,
  accessibility, performance and frontend tests. Also use when a
  prompt asks for a whole module (UI, components and API integration) or several
  modules, to split the work across parallel agents.
  Not for backend-only, database or infrastructure work.
---

# Frontend architecture

These are the team's decisions. Project files win when they differ: the ticket, `CLAUDE.md`, `docs/contracts.md`, then existing code. If a business rule, permission or endpoint is missing, name the gap instead of inventing it.

For framework facts, read the docs installed with the project, because they match its version: search `node_modules/next/dist/docs/llms.txt` in the web app, then open the matching page. Your training data may describe an older Next.js.

## Workflow

1. **Scope.** State in a few lines what you will change and which files. Then start, without waiting for approval. Ask one question only if a wrong guess would mean rebuilding.
2. **Split.** Identify the streams in the request: UI, shared components, API integration, or several modules. For a large module, or two or more modules with separate files, read `references/parallel-work.md` and run parallel agents. Do this without being asked. Do small work yourself, because a new agent starts without context and is slower.
3. **Inspect.** Read the files the task touches, a similar feature, and `package.json`. Not the whole repository.
4. **Reuse.** Look for an existing component, hook, service or parser before writing one.
5. **Read** only the references that match the task (table below).
6. **Build** exactly what was asked, complete with its states. List other ideas; do not build them.
7. **Verify.** Run type check, lint and the related tests. Run the build for route, config or dependency changes. If the same fix fails twice, stop and report the cause.
8. **Report** briefly: what changed, what was checked, what was not, and any risk.

## Where code goes

`app` imports `features`; `features` import shared code; features never import each other.

```text
src/
├── app/                    # routes: params, layout, Suspense, prefetch
├── features/<name>/
│   ├── api/
│   │   ├── <name>Service.ts    # one plain function per endpoint
│   │   ├── <name>Queries.ts    # query keys and queryOptions
│   │   └── hooks/              # one hook per action: useItems.ts, useCreateItem.ts
│   ├── components/         # itemListView.tsx (props only), itemListSection.tsx (hooks)
│   ├── searchParams.ts     # URL parsers
│   ├── schema.ts           # form schema
│   └── types.ts
├── components/ui/          # shadcn primitives
├── components/             # standalone shared components, form/ fields
├── lib/                    # api/, forms/, hooks/, queryClient.ts
├── providers/              # app-wide providers
├── styles/globals.css      # design tokens
└── proxy.ts                # optimistic redirects only
```

Name files and folders in **camelCase** (`itemListView.tsx`), and components and types in PascalCase (`ItemListView`). Exceptions: Next.js special files, shadcn files, and folders that appear in the URL. Create only the files a feature needs.

## Decisions

| Need | Use |
|---|---|
| Read API data in a Client Component | Custom `useQuery` hook |
| Create, update or delete | Custom `useMutation` hook |
| API data for the first view of an interactive page | Server Component awaits a prefetch of the same query; the hook reads it |
| API data only displayed, with no interaction | Server Component calls the service function |
| Search, filters, sort, page, tab, date range | URL, through nuqs |
| Dialog open, input focus, hover | `useState` or `useReducer` |
| Form with several fields | React Hook Form and Zod, shared through `FormProvider` |
| Form with two or more steps | One `useForm` in one `FormProvider` around all steps; step number in the URL |
| Hover, press, or a simple entrance on page load | CSS transition or keyframes |
| Scroll-linked, staggered or sequenced animation | GSAP through `useGSAP` |
| Smooth page scrolling | The one Lenis instance in `providers/` |
| Theme and other rarely changing shared values | Context |
| Often-changing state shared by distant components | zustand, only when it is not URL or server data |
| Content that is the same for everyone | Static, or `use cache` with `cacheLife` |
| Content that depends on cookies or the URL | Server Component inside Suspense |

## Hard rules

Each prevents a failure that is hard to spot in review.

- Components reach the API only through a custom query or mutation hook. No `fetch`, `useQuery` or `useMutation` in a component.
- Shared components know only their props: no API, query, URL, router or feature code. A change in one screen or endpoint then cannot break the others.
- Extend a shared component with an optional prop, a slot or a wrapper. Never add a flag for one screen.
- Pass `signal` in every query function. Without it, outdated requests keep running.
- Each piece of data has one owner. Do not copy query data or URL values into `useState` or a store.
- No fetching or derived state in `useEffect`. Effects connect to something outside React and clean up after themselves.
- Change the URL only through the feature's nuqs hook. Building it from `useSearchParams` loses updates made at the same moment.
- Add `"use client"` only for state, effects, event handlers or browser APIs, as low in the tree as possible.
- Tokens and session IDs never go in `localStorage`, `sessionStorage` or a `NEXT_PUBLIC_` variable.
- The API decides access. `proxy.ts`, layouts and hidden buttons are not security checks.
- Every data view handles loading, empty, error and success.
- Use semantic design tokens and the shared dialog, menu and select. No raw colours in feature code.
- Import Zod as `import * as z from "zod"`. The named import adds far more JavaScript.
- No `any`, no unexplained `as`, no `useMemo`, `useCallback` or `memo` without a measured or stated reason.
- Add a dependency only when it beats the platform and installed packages. Say why.
- Never hide content in CSS or markup for an animation to show later. Hide it from JavaScript, only when motion is allowed, so it stays visible without JavaScript or with reduced motion.
- One Lenis instance for the whole app. Do not also set `scroll-behavior: smooth`.
- Do not refactor unrelated code or another owner's files.

## References

| Read | When the task involves |
|---|---|
| `references/architecture.md` | A new feature, moving code, import boundaries, naming |
| `references/components.md` | Creating or changing a reusable component, props, variants |
| `references/rendering-caching.md` | Pages, layouts, server or client choice, Suspense, `use cache` |
| `references/data-fetching.md` | Services, queries, mutations, custom hooks, API errors |
| `references/url-state.md` | Search, filters, sort, pagination, tabs; choosing where state lives |
| `references/auth-security.md` | Login, sessions, roles, protected pages, tokens, CSRF |
| `references/forms.md` | Any form, multi-step form or validation |
| `references/ui-accessibility.md` | Styling, tokens, dialogs, tables, accessibility |
| `references/animation.md` | GSAP, ScrollTrigger, Lenis, scroll effects, any motion beyond a hover |
| `references/performance.md` | Slow pages, bundle size, images, fonts, scripts |
| `references/testing-tooling.md` | Tests, lint, CI, versions, creating the app |
| `references/parallel-work.md` | A large module, or several modules in one request |

A label or style fix usually needs none. A new feature with a list and a form usually needs components, data-fetching, url-state and forms.
