import { useQuery } from '@tanstack/react-query';

import { sessionQueries } from './sessionQueries';

/** The signed-in user. The query cache is the only owner of the session, so no provider is needed. */
export function useAuth() {
  const { data, error, isPending, refetch } = useQuery(sessionQueries.current());
  return {
    session: data ?? null,
    isPending,
    isAuthenticated: !!data,
    /** Set only when no session is known, so a failed background refresh does not hide the page. */
    error: data === undefined ? error : null,
    retry: () => void refetch(),
  };
}
