import { useMutation, useQueryClient } from '@tanstack/react-query';

import { CANDIDATE, interviewQueries } from '../interviewQueries';
import { interviewService } from '../interviewService';

/** Opens the interview with a code. It can belong to someone else than before, so nothing old is kept. */
export function useOpenInvitation() {
  const queryClient = useQueryClient();
  return useMutation({
    meta: CANDIDATE,
    mutationFn: (code: string) => interviewService.open({ code }),
    onSuccess: () => {
      queryClient.removeQueries({ queryKey: interviewQueries.session().queryKey });
      return queryClient.resetQueries({ queryKey: interviewQueries.info().queryKey });
    },
  });
}
