import { useQueryClient } from '@tanstack/react-query';

import type { ApplicationAnswers, Mark } from '../../types';
import { reviewQueries } from '../reviewQueries';
import { reviewService, type MarkChange } from '../reviewService';
import { useCampaignAction } from './useCampaignAction';

const withChange = <T extends { mark: Mark | null }>(item: T, { changed_by_name, ...change }: MarkChange): T =>
  item.mark?.id === change.id
    ? { ...item, mark: { ...item.mark, ...change, changed_by: changed_by_name, is_ai_suggestion: false } }
    : item;

/** Puts the new mark into the answers on the screen: reading them again would add another line to the history. */
export function useChangeMark(applicationId: string) {
  const queryClient = useQueryClient();
  return useCampaignAction(async ({ id, score, reason }: { id: string; score: number; reason: string }) => {
    const change = await reviewService.changeMark(id, score, reason);
    queryClient.setQueryData(
      reviewQueries.answers(applicationId).queryKey,
      (answers: ApplicationAnswers | undefined) =>
        answers && {
          ...answers,
          attempts: answers.attempts.map((attempt) => ({
            ...attempt,
            test_answers: attempt.test_answers.map((item) => withChange(item, change)),
            turns: attempt.turns.map((item) => withChange(item, change)),
          })),
        },
    );
  });
}
