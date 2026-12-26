import { useMutation, useQueryClient } from '@tanstack/react-query';

import type { InterviewQuestionBody } from '../../types';
import { refreshQuestions } from '../questionsQueries';
import { questionsService } from '../questionsService';

export function useUpdateInterviewQuestion(campaignId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, body }: { id: string; body: Partial<InterviewQuestionBody> }) =>
      questionsService.updateInterview(id, body),
    onSettled: (changed) => refreshQuestions(queryClient, campaignId, changed),
  });
}
