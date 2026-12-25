import { useMutation, useQueryClient } from '@tanstack/react-query';

import { jobQueries } from '../jobsQueries';
import { jobsService } from '../jobsService';

export function useCreateJob() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: jobsService.create,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: jobQueries.lists() }),
  });
}
