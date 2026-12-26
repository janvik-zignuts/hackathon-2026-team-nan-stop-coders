import { useMutation, useQueryClient } from '@tanstack/react-query';

import type { FromSavedBody } from '../../types';
import { refreshQuestions } from '../questionsQueries';
import { questionsService } from '../questionsService';

export function useAddFromSaved(campaignId: string, jobId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: FromSavedBody) => questionsService.addFromSaved(campaignId, jobId, body),
    onSettled: (changed) => refreshQuestions(queryClient, campaignId, changed),
  });
}
