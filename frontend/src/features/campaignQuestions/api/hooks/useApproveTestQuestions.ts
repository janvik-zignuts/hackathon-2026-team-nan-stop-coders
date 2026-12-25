import { useMutation, useQueryClient } from '@tanstack/react-query';

import { refreshQuestions } from '../questionsQueries';
import { questionsService } from '../questionsService';

export function useApproveTestQuestions(campaignId: string, jobId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (ids: string[]) => questionsService.approveTests(campaignId, jobId, ids),
    onSettled: (changed) => refreshQuestions(queryClient, campaignId, changed),
  });
}
