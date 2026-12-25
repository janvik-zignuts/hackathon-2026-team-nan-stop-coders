'use client'; // Error boundaries must be Client Components

import { useEffect } from 'react';

import { RouteErrorFallback } from '@/components/routeErrorFallback';

// Named differently from the global `Error`, which `error instanceof Error` inside the fallback needs unshadowed.
export default function RouteError({ error, retry }: { error: unknown; retry: () => void }) {
  useEffect(() => {
    console.error(error);
  }, [error]);

  return <RouteErrorFallback error={error} retry={retry} />;
}
