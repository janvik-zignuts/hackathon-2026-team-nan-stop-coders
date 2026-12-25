# Components

A shared component must keep working when a feature, an endpoint or a screen changes. It does that by knowing only its props.

Contents: three kinds · rules for shared components · examples · view and section · changing a shared component

## Three kinds

| Kind | Where | Knows about | Example |
|---|---|---|---|
| **Shared** | `components/`, `components/ui/` | Its props only | `Badge`, `DataList` |
| **Feature view** | `features/<name>/components/*View.tsx` | Feature types and props | `ItemListView` |
| **Section** | `features/<name>/components/*Section.tsx` | Hooks, URL and the view | `ItemListSection` |

Data flows down as props. Events go up as callbacks. Only the section knows where data comes from.

## Rules for shared components

**Standalone**

- No API calls, query hooks, URL state, router, stores or feature imports. Take values and callbacks as props. Lint enforces this; see `architecture.md`.
- No business words. `tone="success"`, not `status="claimed"`. The feature maps one to the other.
- Exception: components in `components/form/` may read the React Hook Form context.
- It renders correctly alone, with only its required props.

**Flexible without becoming complicated**

- Accept the native element's props with `ComponentProps<"button">`, and pass the rest through. `className`, `aria-*`, `data-*` and `ref` then work without extra code.
- Merge `className` with `cn()`, with the caller's classes last.
- Use named variants for looks, through `cva`. Not `isBlue` or `isBig`.
- Use `children` or slots such as `empty` and `actions` for content. Not `title2` or `showIconOnLeft`.
- Use a type parameter for lists and selects, so the caller keeps its own types.
- Keep few required props, and give optional ones sensible defaults.
- When two props cannot be used together, use a union type so the wrong mix does not compile.

"Works with any props" comes from native props, variants and slots. A long list of options makes a component harder to change, not more flexible.

**Predictable state**

- The parent owns values that matter outside: `value` with `onValueChange`, or `open` with `onOpenChange`.
- Keep only visual state inside, such as hover. Never copy a prop into `useState`.
- Do not change props, or set outer margins. The parent decides the spacing.

## Examples

Variants and native props:

```tsx
// components/badge.tsx
import { cva, type VariantProps } from "class-variance-authority";
import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";

const badgeVariants = cva("inline-flex items-center rounded-md px-2 py-0.5 text-sm", {
  variants: {
    tone: {
      neutral: "bg-muted text-muted-foreground",
      success: "bg-success text-success-foreground",
      warning: "bg-warning text-warning-foreground",
    },
  },
  defaultVariants: { tone: "neutral" },
});

export type BadgeProps = ComponentProps<"span"> & VariantProps<typeof badgeVariants>;

export function Badge({ tone, className, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ tone }), className)} {...props} />;
}
```

Any row type, every state, replaceable parts:

```tsx
// components/dataList.tsx
import type { ComponentProps, Key, ReactNode } from "react";

export type DataListProps<T> = Omit<ComponentProps<"ul">, "children"> & {
  items: readonly T[] | undefined;
  getKey: (item: T) => Key;
  renderItem: (item: T) => ReactNode;
  isPending?: boolean;
  isRefreshing?: boolean;
  error?: { message: string } | null;
  onRetry?: () => void;
  loading?: ReactNode;
  empty?: ReactNode;
};

export function DataList<T>({
  items, getKey, renderItem, isPending = false, isRefreshing = false, error, onRetry,
  loading = <p role="status">Loading…</p>, empty = <p>Nothing to show yet.</p>, ...listProps
}: DataListProps<T>) {
  if (isPending) return loading;
  if (error) {
    return (
      <div role="alert">
        <p>{error.message}</p>
        {onRetry && <button type="button" onClick={onRetry}>Try again</button>}
      </div>
    );
  }
  if (!items?.length) return empty;
  return (
    <ul aria-busy={isRefreshing} {...listProps}>
      {items.map((item) => <li key={getKey(item)}>{renderItem(item)}</li>)}
    </ul>
  );
}
```

The feature adds the business meaning:

```tsx
// features/items/components/itemStatusBadge.tsx
import { Badge, type BadgeProps } from "@/components/badge";
import type { Item } from "../types";

const tones = { open: "success", claimed: "warning", closed: "neutral" } satisfies Record<Item["status"], BadgeProps["tone"]>;

export const ItemStatusBadge = ({ status }: Pick<Item, "status">) => <Badge tone={tones[status]}>{status}</Badge>;
```

A new status in the API is now a type error in one file, and `Badge` does not change.

## View and section

```tsx
// features/items/components/itemListView.tsx: how it looks
import { DataList, type DataListProps } from "@/components/dataList";
import type { Item } from "../types";
import { ItemStatusBadge } from "./itemStatusBadge";

export type ItemListViewProps = Pick<
  DataListProps<Item>, "items" | "isPending" | "isRefreshing" | "error" | "onRetry"
> & { onResetFilters: () => void };

export function ItemListView({ onResetFilters, ...list }: ItemListViewProps) {
  return (
    <DataList
      {...list}
      aria-label="Items"
      getKey={(item) => item.id}
      renderItem={(item) => <>{item.title} <ItemStatusBadge status={item.status} /></>}
      empty={<p>No items match these filters. <button type="button" onClick={onResetFilters}>Reset filters</button></p>}
    />
  );
}
```

```tsx
// features/items/components/itemListSection.tsx: where the data comes from
"use client";
import { useDebouncedValue } from "@/lib/hooks/useDebouncedValue";
import { useItems } from "../api/hooks/useItems";
import { useItemFilters } from "../useItemFilters";
import { ItemListView } from "./itemListView";

// The only file here that knows about both the data and the view.
export function ItemListSection() {
  const { filters, reset } = useItemFilters();
  const q = useDebouncedValue(filters.q);
  const { data, error, isPending, isPlaceholderData, refetch } = useItems({ ...filters, q });

  return (
    <ItemListView
      items={data?.items}
      isPending={isPending}
      isRefreshing={isPlaceholderData}
      error={error}
      onRetry={() => void refetch()}
      onResetFilters={() => void reset()}
    />
  );
}
```

Split like this when streams are built in parallel, when a view has several states to test, or when it is used in two places. A small component used once may call its hook directly.

## Changing a shared component

1. Find every use before editing.
2. Can the caller solve it with `className`, a slot or a wrapper? Then leave the component alone.
3. If not, add an **optional** prop whose default keeps today's behaviour.
4. For one screen's special case, make a wrapper in that feature. Do not add a flag to the shared component.
5. To rename or remove a prop, update every use in the same change.
6. Test the contract: each state, the callbacks, and that native props pass through.

Move a component to `components/` when a second feature needs it. Remove business words and data access first. Check the existing shared components before creating one.
