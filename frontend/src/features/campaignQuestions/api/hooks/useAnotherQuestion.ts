import { useMutation, useQueryClient } from '@tanstack/react-query';

import { followJob } from '@/lib/api/followJob';

import { refreshQuestions } from '../questionsQueries';
import { questionsService } from '../questionsService';

/** Replaces a question with a new one by AI. Gives `running` when it takes longer than usual. */
export function useAnotherQuestion(campaignId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ stepId, questionId }: { stepId: string; questionId: string }) => {
      const { job_id } = await questionsService.requestAnother(stepId, questionId);
      const result = await followJob(job_id);
      if (result === 'failed') {
        throw new Error('AI could not write another question, or the setup changed meanwhile. Please try again.');
      }
      return result;
    },
    onSettled: () => refreshQuestions(queryClient, campaignId),
  });
}
