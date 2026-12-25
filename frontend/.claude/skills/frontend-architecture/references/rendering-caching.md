# Rendering and caching

Applies to Next.js 16 with Cache Components on, the default for new apps. Check `next.config.ts`. If `cacheComponents` is off, read `guides/caching-without-cache-components.md` in the bundled docs instead.

## Choose

| Content | Approach |
|---|---|
| Same for everyone, rarely changes | Static by default |
| Same for everyone, changes over time | `use cache`, `cacheLife`, `cacheTag` |
| Depends on cookies, headers or URL | Server Component inside Suspense, streamed |
| Interactive | Client Component, as low as possible |
| First view plus later interaction | Awaited prefetch, then the query hook |

## Server and client

- Components are server components until a `"use client"` file imports them.
- To put server content inside a client component, pass it as `children`.
- Props from server to client must be serializable. Send only the fields needed; everything sent is visible in the browser.
- Add `import "server-only"` to files that read secrets or cookies.
- `params` and `searchParams` are promises. Await them below a Suspense boundary so the page shell stays static.
- Layouts do not receive `searchParams` and do not re-render on navigation.

## First view with data

```tsx
// app/(app)/items/page.tsx
export default function ItemsPage({ searchParams }: PageProps<"/items">) {
  return (
    <main>
      <h1>Items</h1>
      <Suspense fallback={<ItemListSkeleton />}>
        <PrefetchedItems searchParams={searchParams} />
      </Suspense>
    </main>
  );
}

async function PrefetchedItems({ searchParams }: Pick<PageProps<"/items">, "searchParams">) {
  const filters = await loadItemSearchParams(searchParams);
  const queryClient = getQueryClient();
  await queryClient.prefetchQuery(itemQueries.list(filters, await serverApi()));
  return (
    <HydrationBoundary state={dehydrate(queryClient)}>
      <ItemListSection />
    </HydrationBoundary>
  );
}
```

Await the prefetch when the client reads with `useQuery`. An unawaited one renders "loading" on the server and data in the browser, which causes hydration error 418. Streaming a pending query needs `useSuspenseQuery`.

If the prefetched data is itself in `use cache`, `dehydrate()` fails because it reads the clock. Follow "Build a prerenderable hydration state" in the bundled TanStack Query guide.

## Caches

Three caches are separate: the Next.js server cache, the Next.js client cache, and TanStack Query in the browser. Give each piece of data one owner. If you use two, note why and invalidate both.

- Never read cookies inside a shared `use cache` function, or put one user's data in it.
- After a Server Action, use `updateTag(tag)` when the user must see the change at once. Use `revalidateTag(tag, "max")` when brief staleness is fine.
- TanStack Query's `invalidateQueries` does not touch the server cache.

## Server Actions and Route Handlers

- The API owns mutations. Use a Server Action only when a mutation must expire a `use cache` tag, or for a simple form that works without JavaScript.
- Treat every action as a public endpoint: validate input and check access inside it.
- Do not read data through Server Actions. The client runs them one at a time.
- Use a Route Handler for webhooks, file proxies or a secret needed in Next.js. Do not call your own Route Handler from a Server Component.

## Loading, errors, hydration

- Give each independent data region its own Suspense boundary, with a fallback the same size as the content.
- Fetch independent data in parallel with `Promise.all` or sibling components.
- Add `error.tsx` per route group and one `global-error.tsx`. Use `catchError` from `next/error` for one region. Its `retry()` fetches again.
- Call `notFound()` for missing records.
- Do not read `Date.now()`, random values, `window` or storage while rendering. Read them in an event or effect, or pass them from the server.
