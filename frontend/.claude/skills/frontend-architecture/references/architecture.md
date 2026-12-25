# Architecture

## Boundaries

| Layer | May import | Holds |
|---|---|---|
| `app/` | features, shared | Routes, layouts, metadata, Suspense, prefetch. Little UI |
| `features/<name>/` | shared, its own files | Everything for one business area |
| `components/`, `lib/` | other shared code | Code with no knowledge of a feature. Components also stay free of data, URL and router code; see `components.md` |

- Inside a feature, import its own files with relative paths. Use the `@/` alias only for shared code. This lets lint block imports between features.
- To combine two features, compose them in `app/` and pass data or `children`.
- Move code to shared folders when a second feature needs it, not before.
- Import files directly. Do not add barrel `index.ts` files: they invite import cycles and pull in unused code.

Enforce the direction with ESLint's built-in rule:

```js
// eslint.config.mjs, inside defineConfig([...])
{
  files: ["src/features/**"],
  rules: {
    "no-restricted-imports": ["error", { patterns: [
      { group: ["@/app/*", "@/features/*"], message: "Features use relative paths inside themselves and never import app or other features." },
    ] }],
  },
},
{
  files: ["src/lib/**"],
  rules: {
    "no-restricted-imports": ["error", { patterns: [
      { group: ["@/app/*", "@/features/*"], message: "Shared code must not know about features or routes." },
    ] }],
  },
},
{
  files: ["src/components/**"],
  rules: {
    "no-restricted-imports": ["error", {
      paths: [
        { name: "@tanstack/react-query", message: "Shared components get data through props." },
        { name: "nuqs", message: "Shared components get values and callbacks through props." },
        { name: "next/navigation", message: "Pass a callback or href as a prop." },
      ],
      patterns: [
        { group: ["@/app/*", "@/features/*", "@/lib/api/*"], message: "Shared components must not know about features, routes or the API." },
      ],
    }],
  },
},
```

## Naming

| Item | Case | Example |
|---|---|---|
| Files and folders | camelCase | `itemsService.ts`, `features/orderItems/` |
| Hook files | camelCase, starting with `use` | `useCreateItem.ts` |
| Component files | camelCase | `itemListView.tsx`, `itemListSection.tsx` |
| Components and types in code | PascalCase | `ItemListView`, `ItemCreate` |
| Functions and variables | camelCase | `toListQuery` |
| Next.js special files | Fixed | `not-found.tsx`, `global-error.tsx` |
| URL folders in `app/` | kebab-case | `app/order-items/` |
| shadcn files in `components/ui/` | As generated | `alert-dialog.tsx` |

In an existing codebase with another convention, follow that one. For a rename that changes only letter case, use `git mv`: macOS and Windows can miss it, and the Linux build then fails.

## Size

- A small feature can be one component. Add folders as it grows.
- Split a component when a part has its own state, data or reuse, not to reach a line count.
- Extract a hook when logic is reused or hides real complexity, not to shorten a file.
- Put constants beside their only user. Put environment access in one validated file.
