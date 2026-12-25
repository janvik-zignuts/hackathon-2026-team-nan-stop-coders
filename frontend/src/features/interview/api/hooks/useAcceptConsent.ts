import { useMutation, useQueryClient } from '@tanstack/react-query';

import { CANDIDATE, interviewQueries } from '../interviewQueries';
import { interviewService } from '../interviewService';

export function useAcceptConsent() {
  const queryClient = useQueryClient();
  return useMutation({
    meta: CANDIDATE,
    mutationFn: interviewService.acceptConsent,
    // Also after a failure: the notice can have a newer version.
    onSettled: () => queryClient.invalidateQueries({ queryKey: interviewQueries.info().queryKey }),
  });
}
