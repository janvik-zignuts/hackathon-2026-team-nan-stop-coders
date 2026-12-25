import { useMutation, useQueryClient } from '@tanstack/react-query';

import { campaignQueries } from '../campaignsQueries';

/**
 * A change that does not answer with the campaign: questions, decisions, added people.
 * Everything about campaigns is read again, also after a refusal, which often means the screen is out of date.
 */
export function useCampaignAction<V, R>(action: (variables: V) => Promise<R>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: action,
    onSettled: () => queryClient.invalidateQueries({ queryKey: campaignQueries.all() }),
  });
}
