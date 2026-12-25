'use client'; // Error boundaries must be Client Components

import { useEffect } from 'react';

import { RouteErrorFallback } from '@/components/routeErrorFallback';

export default function UsersError({ error, retry }: { error: unknown; retry: () => void }) {
  useEffect(() => {
    console.error(error);
  }, [error]);

  return <RouteErrorFallback error={error} retry={retry} title="Couldn't load users" />;
}
