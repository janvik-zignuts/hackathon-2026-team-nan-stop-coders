import { useMutation, useQueryClient } from '@tanstack/react-query';

import { codingTestQueries } from '../codingTestsQueries';
import { codingTestsService } from '../codingTestsService';

export function useSaveProblem() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: codingTestsService.saveProblem,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: codingTestQueries.all() }),
  });
}
