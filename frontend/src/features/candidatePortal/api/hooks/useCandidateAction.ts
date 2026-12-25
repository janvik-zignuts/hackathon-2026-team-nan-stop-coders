import { useMutation, useQueryClient } from '@tanstack/react-query';

import { candidatePortalQueries } from '../candidatePortalQueries';

/** A change by a visitor or candidate. The candidate's page is read again afterwards. */
export function useCandidateAction<V, R>(action: (variables: V) => Promise<R>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: action,
    onSettled: () => queryClient.invalidateQueries({ queryKey: candidatePortalQueries.me().queryKey }),
    meta: { isCandidate: true },
  });
}
