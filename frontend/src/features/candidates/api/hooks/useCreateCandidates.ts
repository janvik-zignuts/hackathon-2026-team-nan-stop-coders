import { useMutation, useQueryClient } from '@tanstack/react-query';

import { candidateQueries } from '../candidatesQueries';
import { candidatesService } from '../candidatesService';
import { useReloadJobs } from './useReloadJobs';

/** Adds several people to one job. Some may be left out, and the answer says why. */
export function useCreateCandidates() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: candidatesService.createMany,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: candidateQueries.lists() }),
    onError: useReloadJobs(),
  });
}
