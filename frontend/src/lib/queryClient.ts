import { environmentManager, MutationCache, QueryCache, QueryClient } from '@tanstack/react-query';

import { ApiError } from '@/lib/api/errors';
import { sessionQueries } from '@/lib/auth/sessionQueries';

function makeQueryClient(): QueryClient {
  // A 401 from any request means the session ended. Clearing it makes RouteGuard send the user to login.
  // A 403 is left alone: the user stays signed in and the view shows the error.
  // A candidate has a cookie of their own: when that one ends, a team member in the same browser stays signed in.
  const onError = (error: unknown, meta: Record<string, unknown> | undefined) => {
    if (error instanceof ApiError && error.status === 401 && !meta?.isCandidate) {
      client.setQueryData(sessionQueries.current().queryKey, null);
    }
  };

  const client = new QueryClient({
    queryCache: new QueryCache({ onError: (error, query) => onError(error, query.meta) }),
    mutationCache: new MutationCache({
      onError: (error, _variables, _result, mutation) => onError(error, mutation.meta),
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
