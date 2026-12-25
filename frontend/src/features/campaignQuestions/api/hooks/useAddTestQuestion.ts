import { useMutation, useQueryClient } from '@tanstack/react-query';

import type { InRound, TestQuestionBody } from '../../types';
import { refreshQuestions } from '../questionsQueries';
import { questionsService } from '../questionsService';

export function useAddTestQuestion(campaignId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: TestQuestionBody & InRound) => questionsService.addTest(campaignId, body),
    onSettled: (changed) => refreshQuestions(queryClient, campaignId, changed),
  });
}
