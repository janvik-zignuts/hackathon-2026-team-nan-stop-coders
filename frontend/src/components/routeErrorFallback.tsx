import { TriangleAlertIcon } from 'lucide-react';

import { Button } from '@/components/ui/button';

type RouteErrorFallbackProps = {
  error: unknown;
  retry: () => void;
  title?: string;
};

// Shared components cannot import the API layer, so this reads the shape rather than the ApiError class.
const requestIdOf = (error: unknown): string | undefined => {
  const requestId = (error as { requestId?: unknown } | null)?.requestId;
  return typeof requestId === 'string' ? requestId : undefined;
};

/** Shared body for a route segment's error.tsx. The segment itself logs the error. */
export function RouteErrorFallback({ error, retry, title = 'Something went wrong' }: RouteErrorFallbackProps) {
  const requestId = requestIdOf(error);
  return (
    <div className="flex min-h-[60vh] flex-col items-center justify-center gap-4 p-8 text-center">
      <TriangleAlertIcon className="size-10 text-destructive" />
      <div className="space-y-1">
        <h2 className="text-lg font-medium">{title}</h2>
        <p className="text-sm text-muted-foreground">
          {error instanceof Error ? error.message : 'An unexpected error occurred.'}
        </p>
        {/* Lets a person give support a single ID, instead of the backend's address. */}
        {requestId && <p className="text-xs text-muted-foreground">Reference: {requestId}</p>}
      </div>
      <Button onClick={() => retry()}>Try again</Button>
    </div>
  );
}
