import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { storeCampaign } from '../campaignCache';
import { campaignQueries } from '../campaignsQueries';
import { campaignsService } from '../campaignsService';

/** Where the skills, rounds and questions of an opening are. Idle without an ID. */
export const useOpeningSetup = (openingId: string | null) => useQuery(campaignQueries.openingSetup(openingId));

/** The variable is the ID of the opening. */
export function useStartOpeningSetup() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: campaignsService.startOpeningSetup,
    onSuccess: async (campaign, openingId) => {
      await storeCampaign(client, campaign);
      // Waits, so that the next step already knows where to save.
      await client.invalidateQueries({ queryKey: campaignQueries.openingSetup(openingId).queryKey });
    },
  });
}
