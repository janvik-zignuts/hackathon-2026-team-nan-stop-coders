import { useMutation, useQueryClient, type QueryKey } from '@tanstack/react-query';

import { sessionQueries } from '@/lib/auth/sessionQueries';

/**
 * A team change, followed by a reload of what it touches. Also after a failure: a refusal often means
 * that the screen is out of date. The session is reloaded because your own access can be affected.
 */
export function useTeamMutation<Variables, Result>(
  mutationFn: (variables: Variables) => Promise<Result>,
  keys: readonly QueryKey[],
) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn,
    onSettled: () =>
      Promise.all(
        [...keys, sessionQueries.current().queryKey].map((queryKey) => queryClient.invalidateQueries({ queryKey })),
      ),
  });
}
