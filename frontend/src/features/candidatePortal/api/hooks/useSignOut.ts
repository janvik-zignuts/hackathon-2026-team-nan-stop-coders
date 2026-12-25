import { useMutation, useQueryClient } from '@tanstack/react-query';

import { candidatePortalQueries } from '../candidatePortalQueries';
import { candidatePortalService } from '../candidatePortalService';

export function useSignOut() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: candidatePortalService.signOut,
    onSuccess: () => queryClient.removeQueries({ queryKey: candidatePortalQueries.all() }),
    meta: { isCandidate: true },
  });
}
