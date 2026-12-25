import { useMutation, useQueryClient } from '@tanstack/react-query';

import { voiceInterviewQueries } from '../voiceInterviewQueries';
import { voiceInterviewsService } from '../voiceInterviewsService';

export function useEvaluateAgain(interviewId: string) {
  const queryClient = useQueryClient();
  const { queryKey } = voiceInterviewQueries.evaluation(interviewId);
  return useMutation({
    mutationFn: () => voiceInterviewsService.evaluateAgain(interviewId),
    // The answer says "processing", which starts asking again until it is ready.
    onSuccess: (result) => queryClient.setQueryData(queryKey, result),
    onError: () => queryClient.invalidateQueries({ queryKey }),
  });
}
