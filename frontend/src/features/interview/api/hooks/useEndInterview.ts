import { useMutation, useQueryClient } from '@tanstack/react-query';

import { CANDIDATE, interviewQueries } from '../interviewQueries';
import { interviewService } from '../interviewService';

export function useEndInterview() {
  const queryClient = useQueryClient();
  return useMutation({
    meta: CANDIDATE,
    mutationFn: interviewService.end,
    retry: 2,
    onSettled: () => queryClient.invalidateQueries({ queryKey: interviewQueries.all() }),
  });
}
