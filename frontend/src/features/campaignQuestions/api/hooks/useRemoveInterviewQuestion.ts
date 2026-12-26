import { useMutation, useQueryClient } from '@tanstack/react-query';

import { refreshQuestions } from '../questionsQueries';
import { questionsService } from '../questionsService';

export function useRemoveInterviewQuestion(campaignId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => questionsService.removeInterview(id),
    onSettled: (changed) => refreshQuestions(queryClient, campaignId, changed),
  });
}
