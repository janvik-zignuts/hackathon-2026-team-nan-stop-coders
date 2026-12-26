import { useMutation, useQueryClient } from '@tanstack/react-query';

import type { TestQuestionBody } from '../../types';
import { refreshQuestions } from '../questionsQueries';
import { questionsService } from '../questionsService';

export function useUpdateTestQuestion(campaignId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, body }: { id: string; body: Partial<TestQuestionBody> }) =>
      questionsService.updateTest(id, body),
    onSettled: (changed) => refreshQuestions(queryClient, campaignId, changed),
  });
}
