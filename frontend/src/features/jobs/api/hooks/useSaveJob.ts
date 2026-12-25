import { useMutation, useQueryClient } from '@tanstack/react-query';

import { jobQueries } from '../jobsQueries';
import { jobsService } from '../jobsService';

export function useSaveJob() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: jobsService.save,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: jobQueries.all() }),
  });
}
