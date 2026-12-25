import { useMutation, useQueryClient } from '@tanstack/react-query';

import { candidateQueries } from '../candidatesQueries';
import { candidatesService } from '../candidatesService';

export function useCreateCandidate() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: candidatesService.create,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: candidateQueries.lists() }),
  });
}
