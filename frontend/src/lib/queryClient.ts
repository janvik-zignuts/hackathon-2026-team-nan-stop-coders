import { environmentManager, MutationCache, QueryCache, QueryClient } from '@tanstack/react-query';

import { ApiError } from '@/lib/api/errors';
import { sessionQueries } from '@/lib/auth/sessionQueries';

function makeQueryClient(): QueryClient {
  // A 401 from any request means the session ended. Clearing it makes RouteGuard send the user to login.
  // A 403 is left alone: the user stays signed in and the view shows the error.
  // A candidate's 401 is marked `meta: { candidate: true }`: it says nothing about the team's session.
  const onError = (error: unknown, meta?: Record<string, unknown>) => {
    if (error instanceof ApiError && error.status === 401 && !meta?.candidate) {
      client.setQueryData(sessionQueries.current().queryKey, null);
    }
  };

  const client = new QueryClient({
    queryCache: new QueryCache({ onError: (error, query) => onError(error, query.meta) }),
    mutationCache: new MutationCache({
      onError: (error, _variables, _context, mutation) => onError(error, mutation.meta),
    }),
    defaultOptions: {
      queries: {
        staleTime: 30_000,
        // Do not retry 4xx answers. Retry anything else — 5xx and network failures (status 0) — twice.
        retry: (count, error) => !(error instanceof ApiError && error.status !== 0 && error.status < 500) && count < 2,
      },
    },
  });
  return client;
}

let browserQueryClient: QueryClient | undefined;

/** A new client for each server request, and one shared client in the browser. */
export const getQueryClient = () =>
  environmentManager.isServer() ? makeQueryClient() : (browserQueryClient ??= makeQueryClient());
