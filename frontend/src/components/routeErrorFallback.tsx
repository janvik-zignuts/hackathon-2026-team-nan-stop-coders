import { TriangleAlertIcon } from 'lucide-react';

import { Button } from '@/components/ui/button';

type RouteErrorFallbackProps = {
  error: unknown;
  retry: () => void;
  title?: string;
};

/** Shared body for a route segment's error.tsx. The segment itself logs the error. */
export function RouteErrorFallback({ error, retry, title = 'Something went wrong' }: RouteErrorFallbackProps) {
  return (
    <div className="flex min-h-[60vh] flex-col items-center justify-center gap-4 p-8 text-center">
      <TriangleAlertIcon className="size-10 text-destructive" />
      <div className="space-y-1">
        <h2 className="text-lg font-medium">{title}</h2>
        <p className="text-sm text-muted-foreground">
          {error instanceof Error ? error.message : 'An unexpected error occurred.'}
        </p>
      </div>
      <Button onClick={() => retry()}>Try again</Button>
    </div>
  );
}
