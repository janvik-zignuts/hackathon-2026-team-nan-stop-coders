# URL state and client state

## Where state lives

Ask: if a colleague opens this link, should they see the same thing? If yes, it belongs in the URL.

| State | Owner | Examples |
|---|---|---|
| URL | nuqs | Search, filters, sort, page, tab, dates, selected record |
| Server | TanStack Query or Server Components | Lists, records, current user |
| Shared client | Context, later zustand | Theme, command menu, unsaved wizard draft |
| Local | `useState`, `useReducer` | Open dialog, focus, hover |

Never put secrets or personal data in the URL; it reaches logs, history and referrers. Create a zustand store per request through a provider, not at module level, or server users can share it.

## Parsers: one file per feature

```ts
// features/items/searchParams.ts
import {
  createLoader, createParser, parseAsNativeArrayOf, parseAsString, parseAsStringLiteral,
  type inferParserType,
} from "nuqs/server"; // this entry works on server and client

export const STATUSES = ["open", "claimed", "closed"] as const;
export const SORTS = ["newest", "title"] as const;

const parseAsPage = createParser({
  parse: (v) => (/^[1-9]\d{0,5}$/.test(v) ? Number(v) : null), // "-1", "abc" -> default
  serialize: String,
});

export const itemSearchParams = {
  q: parseAsString.withDefault(""),
  status: parseAsNativeArrayOf(parseAsStringLiteral(STATUSES)), // ?status=open&status=closed
  sort: parseAsStringLiteral(SORTS).withDefault("newest"),
  page: parseAsPage.withDefault(1).withOptions({ history: "push" }),
};

export const loadItemSearchParams = createLoader(itemSearchParams); // for page.tsx
export type ItemFilters = inferParserType<typeof itemSearchParams>;
```

## Hook: the only writer

```ts
// features/items/useItemFilters.ts
"use client";
export function useItemFilters() {
  const [filters, setParams] = useQueryStates(itemSearchParams);
  return {
    filters,
    // Any filter change resets the page in the same URL update.
    setFilters: (patch: Partial<Omit<ItemFilters, "page">>) =>
      setParams({ ...patch, page: null }, { history: "replace" }),
    setPage: (page: number) => setParams({ page }),
    reset: () => setParams(null), // leaves other features' parameters alone
  };
}
```

## Search box

The input stays instant; only the request waits.

```tsx
const { filters, setFilters } = useItemFilters();
const q = useDebouncedValue(filters.q); // lib/hooks, 300 ms
const { data, error, isPending } = useItems({ ...filters, q });

<input type="search" value={filters.q} onChange={(e) => setFilters({ q: e.target.value })} />
```

```ts
// lib/hooks/useDebouncedValue.ts
export function useDebouncedValue<T>(value: T, ms = 300): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const id = setTimeout(() => setDebounced(value), ms);
    return () => clearTimeout(id);
  }, [value, ms]);
  return debounced;
}
```

When a Server Component renders the list instead, use `shallow: false` with `limitUrlUpdates: debounce(300)` and a transition.

## Rules

- **History:** `replace` for search, filters and sort. `push` for page, tab and opened record, so Back works as people expect.
- **Several values:** set them in one call.
- **New value from old:** use the updater, `setParams((old) => ...)`, so quick clicks are not lost.
- **Names:** short, lowercase, and the same as the API where possible.
- **Compound filters:** separate keys such as `from` and `to`. No JSON in the URL.
- **Bad input:** parsers return the default. Ranges that depend on each other need a check after parsing.
- **Setup:** `NuqsAdapter` from `nuqs/adapters/next/app` wraps the app in `providers.tsx`.
- **Suspense:** any component that reads parameters needs a boundary, or the production build fails even though development works.
- **One simple link:** `<Link href="?tab=team">` is fine when no other parameter must survive.
