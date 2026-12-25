import { useMutation, useQueryClient } from '@tanstack/react-query';

import type { BackgroundJobStatus } from '../../types';
import { candidateQueries } from '../candidatesQueries';
import { candidatesService } from '../candidatesService';

/** Compares the resume with the job again. Pending until the new match is ready, for 2 minutes at most. */
export function useMatchAgain(id: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (onStatus: (status: BackgroundJobStatus) => void) => candidatesService.matchAgain(id, onStatus),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: candidateQueries.detail(id).queryKey });
      void queryClient.invalidateQueries({ queryKey: candidateQueries.lists() });
      // Reset, so that it starts to ask often again if the server is still busy with it.
      return queryClient.resetQueries({ queryKey: candidateQueries.resumeMatch(id, true).queryKey });
    },
  });
}
