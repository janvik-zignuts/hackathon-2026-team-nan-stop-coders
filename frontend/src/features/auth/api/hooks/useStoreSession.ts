import { useQueryClient } from '@tanstack/react-query';

import { sessionQueries } from '@/lib/auth/sessionQueries';
import type { Session } from '@/lib/auth/types';

/** Makes a new session the current one. GuestGuard then opens the workspace. */
export function useStoreSession() {
  const queryClient = useQueryClient();
  const { queryKey } = sessionQueries.current();
  return async (session: Session) => {
    await queryClient.cancelQueries({ queryKey }); // a late "signed out" answer must not overwrite this
    // Data left from an expired session may belong to another user.
    queryClient.removeQueries({ predicate: (query) => query.queryKey[0] !== queryKey[0] });
    queryClient.setQueryData(queryKey, session);
  };
}
