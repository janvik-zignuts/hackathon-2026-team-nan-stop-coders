import { useMutation, useQueryClient } from '@tanstack/react-query';

import { candidatePortalQueries } from '../candidatePortalQueries';
import { candidatePortalService } from '../candidatePortalService';

export function useSignIn() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: candidatePortalService.signIn,
    // Another person may have used this device before.
    onSuccess: () => queryClient.removeQueries({ queryKey: candidatePortalQueries.all() }),
    meta: { isCandidate: true },
  });
}
