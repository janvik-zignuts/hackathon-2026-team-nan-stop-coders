import { useMutation, useQueryClient } from '@tanstack/react-query';

import { reportQueries } from '../reportsQueries';
import { reportsService } from '../reportsService';

export function useRemoveResumeQuestion(applicationId: string) {
  const queryClient = useQueryClient();
  const { queryKey } = reportQueries.resumeQuestions(applicationId);
  return useMutation({
    mutationFn: (questionId: string) => reportsService.removeResumeQuestion(applicationId, questionId),
    // The answer is the whole list.
    onSuccess: (questions) => queryClient.setQueryData(queryKey, questions),
    // Someone may have started the interview or removed the question.
    onError: () => queryClient.invalidateQueries({ queryKey }),
  });
}
