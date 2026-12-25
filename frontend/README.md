# Next.js Starter

Next.js, TypeScript, Tailwind CSS, shadcn/ui, TanStack Query, React Hook Form and Zod.

## Start

```bash
npm install
cp .env.example .env.local
npm run dev
```

Set `API_ORIGIN` in `.env.local` to your backend, then restart.

## Folder structure

```text
.claude/                          frontend-architecture skill for Claude Code
src/
├── app/                          routes only
│   ├── (auth)/login/page.tsx     login page
│   ├── layout.tsx
│   └── page.tsx                  opens the login page for now
├── components/
│   ├── ui/                       shadcn/ui components
│   └── form/                     form fields shared by every form
├── features/                     one folder for each module
│   └── auth/
│       ├── api/
│       │   ├── authService.ts    API calls
│       │   └── hooks/useLogin.ts one hook for each API action
│       ├── components/loginForm.tsx
│       ├── schema.ts             form validation
│       └── types.ts              API types
├── lib/
│   ├── api/                      API client and errors
│   ├── forms/                    shows API errors on form fields
│   └── queryClient.ts
├── providers/                    app-wide providers
└── styles/globals.css            default shadcn variables
```

Create these when you first need them: `components/layout/` for the header, footer and sidebar, `lib/hooks/` for shared hooks, and more route groups such as `app/(admin)` and `app/(public)`.

Files and folders are camelCase. shadcn files, Next.js files and URL folders keep their own names.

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
