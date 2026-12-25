import type { ReactNode } from 'react';

import { LoadingRegion } from '@/components/skeletons';
import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/skeleton';

type AsyncContentProps<T> = {
  /** undefined while loading. */
  data: T | undefined;
  error?: { message: string } | null;
  onRetry?: () => void;
  /** What is being loaded, such as "Loading jobs…". */
  loadingLabel?: string;
  /** The loading placeholder, shaped like the content. See `components/skeletons.tsx`. */
  skeleton?: ReactNode;
  children: (data: T) => ReactNode;
};

/** Loading and error states for a view. The view itself handles an empty result. */
export function AsyncContent<T>({
  data,
  error,
  onRetry,
  loadingLabel = 'Loading…',
  skeleton,
  children,
}: AsyncContentProps<T>) {
  if (data !== undefined) return children(data);

  if (error) {
    return (
      <div role="alert" className="flex flex-col items-start gap-3 rounded-xl bg-danger p-6 text-danger-foreground">
        <p className="font-bold">{error.message}</p>
        {onRetry && (
          <Button type="button" variant="outline" className="text-foreground" onClick={onRetry}>
            Try again
          </Button>
        )}
      </div>
    );
  }

  if (skeleton) return <LoadingRegion label={loadingLabel}>{skeleton}</LoadingRegion>;

  return (
    <div role="status" className="flex flex-col gap-4">
      <span className="sr-only">{loadingLabel}</span>
      <Skeleton className="h-32 rounded-xl motion-reduce:animate-none" />
      <Skeleton className="h-48 rounded-xl motion-reduce:animate-none" />
    </div>
  );
}
