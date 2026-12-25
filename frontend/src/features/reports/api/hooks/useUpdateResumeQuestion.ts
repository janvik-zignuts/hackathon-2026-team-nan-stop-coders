import { useMutation, useQueryClient } from '@tanstack/react-query';

import type { ResumeQuestionPatch } from '../../types';
import { reportQueries } from '../reportsQueries';
import { reportsService } from '../reportsService';

export function useUpdateResumeQuestion(applicationId: string) {
  const queryClient = useQueryClient();
  const { queryKey } = reportQueries.resumeQuestions(applicationId);
  return useMutation({
    mutationFn: ({ questionId, body }: { questionId: string; body: ResumeQuestionPatch }) =>
      reportsService.updateResumeQuestion(applicationId, questionId, body),
    // The answer is the whole list.
    onSuccess: (questions) => queryClient.setQueryData(queryKey, questions),
    // Someone may have started the interview or removed the question.
    onError: () => queryClient.invalidateQueries({ queryKey }),
  });
}
