import { useMutation, useQueryClient } from '@tanstack/react-query';

import { ApiError } from '@/lib/api/errors';

import type { Campaign } from '../../types';
import { campaignQueries } from '../campaignsQueries';

/** A change that answers with the whole campaign. */
export function useCampaignChange<V>(change: (variables: V) => Promise<Campaign>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: change,
    // One change at a time: each moves the campaign's version on, and the next must send the new one.
    scope: { id: 'campaignChange' },
    onSuccess: async (campaign) => {
      const { queryKey } = campaignQueries.detail(campaign.id);
      await queryClient.cancelQueries({ queryKey });
      queryClient.setQueryData(queryKey, campaign);
      void queryClient.invalidateQueries({ queryKey: campaignQueries.lists() });
      void queryClient.invalidateQueries({ queryKey: campaignQueries.missing(campaign.id).queryKey });
    },
    // Someone else saved first, or the campaign moved on: show how it is now.
    onError: (error) => {
      if (error instanceof ApiError && error.status === 409) {
        void queryClient.invalidateQueries({ queryKey: campaignQueries.all() });
      }
    },
  });
}
