import { useMutation, useQueryClient } from '@tanstack/react-query';

import type { TestQuestion } from '../../types';
import { questionQueries, refreshQuestions } from '../questionsQueries';
import { questionsService } from '../questionsService';

function reorder(questions: readonly TestQuestion[], ids: readonly string[]) {
  const byId = new Map(questions.map((question) => [question.id, question]));
  const next = ids.flatMap((id) => byId.get(id) ?? []);
  const moving = new Set(ids);
  let index = 0;
  return questions.map((question) => (moving.has(question.id) ? (next[index++] ?? question) : question));
}

/** Shows the new order at once, so that several quick moves follow one another. */
export function useOrderTestQuestions(campaignId: string, jobId: string) {
  const queryClient = useQueryClient();
  const { queryKey } = questionQueries.list(campaignId, jobId);
  const mutationKey = ['order-test-questions', campaignId, jobId];

  return useMutation({
    mutationKey,
    // One after the other: the last order must also be the last to arrive.
    scope: { id: mutationKey.join(':') },
    mutationFn: (ids: string[]) => questionsService.orderTests(campaignId, jobId, ids),
    onMutate: async (ids) => {
      await queryClient.cancelQueries({ queryKey });
      queryClient.setQueryData(
        queryKey,
        (current) =>
          current && {
            ...current,
            // Only the questions of this round change places. Those of another round stay where they are.
            test_questions: reorder(current.test_questions, ids),
          },
      );
    },
    // Only after the last move. An answer to an earlier one would undo the moves that are still waiting.
    onSettled: (changed) =>
      queryClient.isMutating({ mutationKey }) === 1 ? refreshQuestions(queryClient, campaignId, changed) : undefined,
  });
}
