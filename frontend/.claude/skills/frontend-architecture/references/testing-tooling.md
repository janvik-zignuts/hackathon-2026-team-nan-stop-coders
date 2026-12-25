# Testing and tooling

## What to test

| Level | Covers | Tool |
|---|---|---|
| Unit | Parsers, query keys, services, error mapping, schemas | Vitest |
| Component | Shared components, forms, filters, mutation hooks | Vitest, React Testing Library |
| End to end | Main journey, sign-in, access denied, Back button, failed API | Playwright |
| Accessibility | Automated scan of key pages, plus a keyboard walk | axe with Playwright |

Always test parsers, error mapping, permission denial and the P0 journey. Do not test library behaviour or styling. Vitest cannot render async Server Components, so cover pages with Playwright.

```ts
// features/items/searchParams.test.ts
import { expect, it } from "vitest";
import { loadItemSearchParams } from "./searchParams";

it("falls back to defaults for invalid values", () => {
  expect(loadItemSearchParams("?page=-1&status=bogus&status=open")).toEqual({
    q: "", status: ["open"], sort: "newest", page: 1,
  });
});
```

```tsx
// features/items/useItemFilters.test.tsx, run in jsdom
import { act, renderHook } from "@testing-library/react";
import { withNuqsTestingAdapter, type OnUrlUpdateFunction } from "nuqs/adapters/testing";
import { expect, it, vi } from "vitest";
import { useItemFilters } from "./useItemFilters";

it("resets the page when a filter changes", async () => {
  const onUrlUpdate = vi.fn<OnUrlUpdateFunction>();
  const { result } = renderHook(() => useItemFilters(), {
    wrapper: withNuqsTestingAdapter({ searchParams: "?page=3", onUrlUpdate }),
  });
  await act(() => result.current.setFilters({ q: "rice" }));
  expect(onUrlUpdate.mock.lastCall?.[0].queryString).toBe("?q=rice");
});
```

- Test races on purpose: answer the first request after the second and expect the newer result.
- For mutation hooks, wrap in a new `QueryClientProvider` per test with `retry: false`.
- Query by role and label. Wait for a visible result, never for a fixed time.
- Mock at the network or service boundary, not inside TanStack Query.

## Checks

`tsc --noEmit`, `eslint`, `vitest run`, `next build`. CI runs all four, regenerates the API types, and fails if `schema.d.ts` changes. Report a check you could not run; do not assume it passes.

```js
// eslint.config.mjs, after the Next.js configs
...pluginQuery.configs["flat/recommended-strict"], // @tanstack/eslint-plugin-query
{
  rules: {
    // The API client changes how data is fetched, not which data.
    "@tanstack/query/exhaustive-deps": ["error", { allowlist: { variables: ["client"] } }],
  },
},
```

Keep Prettier on defaults. TypeScript stays `strict`.

```ts
// vitest.config.mts
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  resolve: { tsconfigPaths: true },
  test: { environment: "jsdom" },
});
```

## Versions (checked December 2026)

Follow the lockfile in an existing app. For a new one:

- TypeScript 5.9. `eslint-config-next` 16.5 needs a version below 6.1 and `openapi-typescript` 7 needs 5.x.
- Node.js 24.15 or later in the 24 line, which the Next.js guide asks for with Vitest 5 and jsdom 31.
- `@types/node` 24. The generator installs 20, and Vitest 5 then refuses to install.

## Creating the app

Only when the project has no `package.json` and the event rules allow it.

1. The generator stops if the folder contains `README.md` or `CLAUDE.md`. Move them out first.
2. `npx create-next-app@latest . --ts --tailwind --eslint --app --src-dir --import-alias "@/*" --use-npm --disable-git`
3. Create `CLAUDE.md` with the single line `@AGENTS.md`. Next.js writes its agent rules to `AGENTS.md`, and Claude Code may skip that file in a repository that has a `CLAUDE.md`.
4. Install: `nuqs @tanstack/react-query openapi-fetch zod react-hook-form @hookform/resolvers server-only class-variance-authority clsx tailwind-merge`, and for development `@types/node@24 openapi-typescript @tanstack/eslint-plugin-query vitest jsdom @testing-library/react @testing-library/dom @vitejs/plugin-react @playwright/test`.
5. Replace the Google fonts in `layout.tsx` with local fonts.
6. Add the rewrite, `lib/api`, `lib/queryClient.ts` and `providers/appProviders.tsx`:

```tsx
"use client";
export function AppProviders({ children }: { children: React.ReactNode }) {
  return (
    <NuqsAdapter>
      <QueryClientProvider client={getQueryClient()}>{children}</QueryClientProvider>
    </NuqsAdapter>
  );
}
```

7. Commit the lockfile. Build one list and one form as the pattern for later features.
8. Deploy early, and test streamed AI responses through the rewrite before relying on them.
