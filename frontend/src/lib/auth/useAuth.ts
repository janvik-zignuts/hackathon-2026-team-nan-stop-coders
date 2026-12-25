import { useQuery } from '@tanstack/react-query';

import { sessionQueries } from './sessionQueries';

type UseAuthOptions = {
  /**
   * False for GuestGuard: the login pages must not check the session on their own.
   * They still see it the moment something else populates it (a login, or RouteGuard
   * having already checked it this session), because a query keeps reading the cache
   * while disabled; it only skips fetching on its own.
   */
  enabled?: boolean;
};

/** The signed-in user. The query cache is the only owner of the session, so no provider is needed. */
export function useAuth({ enabled = true }: UseAuthOptions = {}) {
  const { data, error, isPending, refetch } = useQuery({ ...sessionQueries.current(), enabled });
  return {
    session: data ?? null,
    isPending,
    isAuthenticated: !!data,
    /** Set only when no session is known, so a failed background refresh does not hide the page. */
    error: data === undefined ? error : null,
    retry: () => void refetch(),
  };
}
