import { environmentManager, QueryClient } from '@tanstack/react-query';

import { ApiError } from '@/lib/api/errors';

const makeQueryClient = () =>
  new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 30_000,
        // Do not retry 4xx answers. Retry anything else twice.
        retry: (count, error) => !(error instanceof ApiError && error.status < 500) && count < 2,
      },
    },
  });

let browserQueryClient: QueryClient | undefined;

/** A new client for each server request, and one shared client in the browser. */
export const getQueryClient = () =>
  environmentManager.isServer() ? makeQueryClient() : (browserQueryClient ??= makeQueryClient());
