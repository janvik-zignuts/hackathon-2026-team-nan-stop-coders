# Data fetching

Contents: layers · API client · service · queries · query hooks · mutation hooks · using hooks · defaults · errors

## Layers

| Layer | Responsibility | Must not contain |
|---|---|---|
| Service, `itemsService.ts` | Endpoint, parameters, types | React, cache, toasts |
| Queries, `itemsQueries.ts` | Keys, `queryOptions`, cancellation | JSX, component state |
| Hooks, `hooks/use*.ts` | `useQuery` or `useMutation`, invalidation, optimistic update | Form reset, navigation, UI text |

Options hold the logic and hooks stay thin, because hooks cannot run in a Server Component and prefetching needs the same key and function.

## API client

The browser calls `/api/v1/*` on the Next.js origin. A rewrite sends it to FastAPI, so cookies stay first-party and no CORS setup is needed.

```ts
// next.config.ts. Set API_ORIGIN at build time and at run time.
rewrites: async () => [
  { source: "/api/v1/:path*", destination: `${process.env.API_ORIGIN}/api/v1/:path*` },
],
```

```ts
// lib/api/client.ts
import createClient from "openapi-fetch";
import type { paths } from "./schema";
import { toApiError } from "./errors";

export const api = createClient<paths>({ baseUrl: "" });
export type ApiClient = typeof api;
export type RequestOptions = { client?: ApiClient; signal?: AbortSignal };

export async function unwrap<T>(
  call: Promise<{ data?: T; error?: unknown; response: Response }>,
): Promise<T> {
  const { data, error, response } = await call;
  if (!response.ok) throw toApiError(error, response);
  return data as T;
}

export const withTimeout = (signal?: AbortSignal, ms = 15_000) =>
  AbortSignal.any([AbortSignal.timeout(ms), ...(signal ? [signal] : [])]);
```

```ts
// lib/api/server.ts: for Server Components, forwards the user's cookies
import "server-only";
import { cookies } from "next/headers";
import createClient from "openapi-fetch";
import type { paths } from "./schema";

export async function serverApi() {
  const cookie = (await cookies()).toString();
  return createClient<paths>({ baseUrl: process.env.API_ORIGIN, headers: { cookie } });
}
```

`lib/api/schema.d.ts` is generated: `npx openapi-typescript <openapi.json or URL> -o src/lib/api/schema.d.ts`. Never edit it, and never write a type for a backend model by hand. Before the endpoint exists, agree the contract and generate from the draft schema.

## Service

```ts
// features/items/api/itemsService.ts
export const itemsService = {
  list: (query: ItemListQuery, { client = api, signal }: RequestOptions = {}) =>
    unwrap(client.GET("/api/v1/items", { params: { query }, signal: withTimeout(signal) })),
  get: (id: number, { client = api, signal }: RequestOptions = {}) =>
    unwrap(
      client.GET("/api/v1/items/{item_id}", {
        params: { path: { item_id: id } },
        signal: withTimeout(signal),
      }),
    ),
  create: (body: ItemCreate) => unwrap(api.POST("/api/v1/items", { body })),
  update: (id: number, body: ItemUpdate) =>
    unwrap(api.PATCH("/api/v1/items/{item_id}", { params: { path: { item_id: id } }, body })),
  remove: (id: number) =>
    unwrap(api.DELETE("/api/v1/items/{item_id}", { params: { path: { item_id: id } } })),
};
```

```ts
// features/items/types.ts
type Schemas = components["schemas"];
export type Item = Schemas["Item"];
export type ItemCreate = Schemas["ItemCreate"];
export type ItemUpdate = Schemas["ItemUpdate"];
export type ItemListQuery = NonNullable<operations["listItems"]["parameters"]["query"]>;
```

## Queries

```ts
// features/items/api/itemsQueries.ts
const toListQuery = (f: ItemFilters) => ({
  ...f,
  q: f.q.trim(),
  status: [...new Set(f.status)].sort(), // same filters, same key
});

export const itemQueries = {
  all: () => ["items"] as const,
  lists: () => [...itemQueries.all(), "list"] as const,

  // `client` is passed only by Server Components.
  list: (filters: ItemFilters, client?: ApiClient) => {
    const query = toListQuery(filters);
    return queryOptions({
      queryKey: [...itemQueries.lists(), query],
      queryFn: ({ signal }) => itemsService.list(query, { client, signal }),
      placeholderData: keepPreviousData, // keeps the old page visible while the next loads
    });
  },

  // null means nothing is selected yet, so no request is sent.
  detail: (id: number | null) =>
    queryOptions({
      queryKey: [...itemQueries.all(), "detail", id],
      queryFn: id === null ? skipToken : ({ signal }) => itemsService.get(id, { signal }),
    }),
};
```

Everything that changes the result belongs in the key. Tenant or user scope does too, unless the cache is cleared on every switch.

## Query hooks

```ts
export const useItems = (filters: ItemFilters) => useQuery(itemQueries.list(filters));
export const useItem = (id: number | null) => useQuery(itemQueries.detail(id));
```

- One hook per action, one file each, only for actions the product uses.
- Do not let hooks accept every `useQuery` option; types become unreliable. For a derived value, add a hook with `select`, such as `useItemCount`.
- For infinite lists, use `infiniteQueryOptions` and `useInfiniteQuery` with a cursor from the API.

## Mutation hooks

```ts
export function useCreateItem() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: itemsService.create,
    // Returning the promise keeps isPending true until the list is fresh.
    onSuccess: () => queryClient.invalidateQueries({ queryKey: itemQueries.lists() }),
  });
}

export function useDeleteItem() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: itemsService.remove,
    onSuccess: (_data, id) => {
      queryClient.removeQueries({ queryKey: itemQueries.detail(id).queryKey });
      return queryClient.invalidateQueries({ queryKey: itemQueries.lists() });
    },
  });
}
```

Update optimistically only where instant feedback matters and failure is rare:

```ts
type Variables = { id: number; patch: ItemUpdate };

export function useUpdateItem() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, patch }: Variables) => itemsService.update(id, patch),
    onMutate: async ({ id, patch }) => {
      const { queryKey } = itemQueries.detail(id);
      await queryClient.cancelQueries({ queryKey }); // a late response must not overwrite this
      const previous = queryClient.getQueryData(queryKey);
      if (previous) {
        queryClient.setQueryData(queryKey, {
          ...previous,
          title: patch.title ?? previous.title,
          status: patch.status ?? previous.status,
        });
      }
      return { previous };
    },
    onError: (_error, { id }, result) => {
      if (result?.previous) queryClient.setQueryData(itemQueries.detail(id).queryKey, result.previous);
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: itemQueries.all() }),
  });
}
```

Mutations run in parallel by default. When order matters, give related ones the same `scope: { id: "..." }`.

## Using hooks

```tsx
const deleteItem = useDeleteItem();
deleteItem.mutate(id, { onSuccess: () => toast("Item deleted") });
```

Cache work stays in the hook. Toasts, form reset and navigation go in the `mutate` callbacks, which are skipped if the component has unmounted. In React Hook Form submits, await `mutateAsync` instead; see `forms.md`.

Render states in this order: `isPending`, `error` with a retry button, empty, data. Use `isPlaceholderData` to mark a list as refreshing.

## Defaults

```ts
// lib/queryClient.ts
const make = () =>
  new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 30_000, // above 0, or hydrated data refetches at once
        retry: (count, err) => !(err instanceof ApiError && err.status < 500) && count < 2,
      },
    },
  });

let browserClient: QueryClient | undefined;
// One per server request, so users never share a cache. One in the browser.
export const getQueryClient = () =>
  environmentManager.isServer() ? make() : (browserClient ??= make());
```

Import `environmentManager` from `@tanstack/react-query`. Set `staleTime` per query when the data's nature is known.

## Errors

```ts
// lib/api/errors.ts
export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
    readonly fieldErrors: Record<string, string> = {},
    readonly requestId?: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

type FastApiIssue = { loc: (string | number)[]; msg: string };

export function toApiError(body: unknown, res: Response): ApiError {
  const detail = (body as { detail?: unknown } | undefined)?.detail;
  const requestId = res.headers.get("x-request-id") ?? undefined;
  if (Array.isArray(detail)) { // FastAPI 422
    const fields = Object.fromEntries(
      (detail as FastApiIssue[]).map((i) => [i.loc.slice(1).join("."), i.msg]),
    );
    return new ApiError(res.status, "Please check the highlighted fields.", fields, requestId);
  }
  const message = typeof detail === "string" ? detail : "Something went wrong.";
  return new ApiError(res.status, message, {}, requestId);
}
```

If `docs/contracts.md` defines another error shape, change this one function. Generated types are not runtime checks: validate AI output, third-party data, storage and messages with Zod.
