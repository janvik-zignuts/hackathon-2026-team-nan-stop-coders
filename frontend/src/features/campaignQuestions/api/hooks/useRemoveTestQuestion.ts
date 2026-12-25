import { useMutation, useQueryClient } from '@tanstack/react-query';

import { refreshQuestions } from '../questionsQueries';
import { questionsService } from '../questionsService';

export function useRemoveTestQuestion(campaignId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => questionsService.removeTest(id),
    onSettled: (changed) => refreshQuestions(queryClient, campaignId, changed),
  });
}
