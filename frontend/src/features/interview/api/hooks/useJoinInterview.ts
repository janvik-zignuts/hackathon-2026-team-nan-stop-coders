import { useMutation, useQueryClient } from '@tanstack/react-query';

import { CANDIDATE, interviewQueries } from '../interviewQueries';
import { interviewService } from '../interviewService';

/** Starts the interview, or gives a new token for the same room. */
export function useJoinInterview() {
  const queryClient = useQueryClient();
  return useMutation({
    meta: CANDIDATE,
    mutationFn: interviewService.join,
    onSettled: () => queryClient.invalidateQueries({ queryKey: interviewQueries.info().queryKey }),
  });
}
