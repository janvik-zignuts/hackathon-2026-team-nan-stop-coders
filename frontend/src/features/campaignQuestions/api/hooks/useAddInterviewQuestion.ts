import { useMutation, useQueryClient } from '@tanstack/react-query';

import type { InRound, InterviewQuestionBody } from '../../types';
import { refreshQuestions } from '../questionsQueries';
import { questionsService } from '../questionsService';

export function useAddInterviewQuestion(campaignId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: InterviewQuestionBody & InRound) => questionsService.addInterview(campaignId, body),
    onSettled: (changed) => refreshQuestions(queryClient, campaignId, changed),
  });
}
