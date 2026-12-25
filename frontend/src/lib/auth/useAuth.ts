import { useQuery } from '@tanstack/react-query';

import { sessionQueries } from './sessionQueries';

type UseAuthOptions = {
  /**
   * False when there is nothing to check, such as a login page without a session cookie.
   * The query still reads the cache, so a login is seen at once.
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
