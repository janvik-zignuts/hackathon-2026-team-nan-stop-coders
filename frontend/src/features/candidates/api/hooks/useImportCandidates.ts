import { useMutation, useQueryClient } from '@tanstack/react-query';

import { candidateQueries } from '../candidatesQueries';
import { candidatesService } from '../candidatesService';

export function useImportCandidates() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: candidatesService.importRows,
    // A large file is saved in parts, so some rows may be added before an error.
    onSettled: () => queryClient.invalidateQueries({ queryKey: candidateQueries.lists() }),
  });
}
