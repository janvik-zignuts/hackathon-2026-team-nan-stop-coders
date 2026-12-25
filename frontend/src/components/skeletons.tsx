import type { ReactNode } from 'react';

import { Panel } from '@/components/panel';
import { Skeleton } from '@/components/ui/skeleton';
import { cn } from '@/lib/utils';

// The building blocks of the loading screens. Each takes the shape of the real thing, so nothing moves
// when the data arrives. They are decoration: put them inside a `LoadingRegion`.

/** Tells screen readers what is loading, and hides the placeholder shapes from them. */
export function LoadingRegion({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div role="status">
      <span className="sr-only">{label}</span>
      <div aria-hidden className="flex flex-col gap-6">
        {children}
      </div>
    </div>
  );
}

export function StatsSkeleton({ count, className }: { count: number; className?: string }) {
  return (
    <div className={cn('grid gap-4 sm:grid-cols-2 xl:grid-cols-4', className)}>
      {Array.from({ length: count }, (_, index) => (
        <Panel as="div" key={index}>
          <div className="flex items-center gap-3">
            <Skeleton className="size-9 rounded-full" />
            <Skeleton className="h-4 w-28" />
          </div>
          <Skeleton className="h-10 w-20" />
          <Skeleton className="h-4 w-4/5" />
        </Panel>
      ))}
    </div>
  );
}

/** A title over rows of label and value. */
export function DetailsSkeleton({ rows = 4 }: { rows?: number }) {
  return (
    <div className="flex flex-col gap-4">
      {Array.from({ length: rows }, (_, index) => (
        <div key={index} className="flex items-center justify-between gap-6">
          <Skeleton className="h-4 w-24" />
          <Skeleton className="h-4 w-40 max-w-1/2" />
        </div>
      ))}
    </div>
  );
}

export function PanelSkeleton({ rows }: { rows?: number }) {
  return (
    <Panel as="div">
      <Skeleton className="h-6 w-36" />
      <DetailsSkeleton rows={rows} />
    </Panel>
  );
}

/** Search and dropdowns, each under its label. */
export function FiltersSkeleton({ fields = 2 }: { fields?: number }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-4">
      {Array.from({ length: fields }, (_, index) => (
        <div key={index} className={cn('flex flex-col gap-2', index === 0 ? 'flex-1 basis-64 sm:max-w-md' : 'w-56')}>
          <Skeleton className="h-4 w-24" />
          <Skeleton className="h-12 rounded-lg" />
        </div>
      ))}
    </div>
  );
}

export function PillsSkeleton({ count = 3 }: { count?: number }) {
  return (
    <div className="flex flex-wrap gap-2">
      {Array.from({ length: count }, (_, index) => (
        <Skeleton key={index} className="h-11 w-28 rounded-full" />
      ))}
    </div>
  );
}

export function FormSkeleton({ fields = 4 }: { fields?: number }) {
  return (
    <div className="flex flex-col gap-4">
      {Array.from({ length: fields }, (_, index) => (
        <div key={index} className="flex flex-col gap-2">
          <Skeleton className="h-4 w-28" />
          <Skeleton className="h-12 rounded-lg" />
        </div>
      ))}
      <Skeleton className="h-11 w-32 self-end rounded-full" />
    </div>
  );
}
