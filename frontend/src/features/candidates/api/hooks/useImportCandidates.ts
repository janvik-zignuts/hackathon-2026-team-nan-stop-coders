import { useMutation, useQueryClient } from '@tanstack/react-query';

import { candidateQueries } from '../candidatesQueries';
import { candidatesService } from '../candidatesService';

export function useImportCandidates() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: candidatesService.importRows,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: candidateQueries.lists() }),
  });
}
