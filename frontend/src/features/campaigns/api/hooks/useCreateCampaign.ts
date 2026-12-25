import { useMutation, useQueryClient } from '@tanstack/react-query';

import { storeCampaign } from '../campaignCache';
import { campaignsService } from '../campaignsService';

/**
 * Creates the draft, then names it: the API takes the name in a request of its own. The draft already exists by
 * then, so a failure there is reported and does not make a second draft.
 */
export function useCreateCampaign() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async ({ name }: { name: string }) => {
      let campaign = await campaignsService.create();
      try {
        if (campaign.setup) {
          campaign = await campaignsService.update(campaign.id, { updated_at: campaign.setup.updated_at, name });
        }
      } catch {
        return { campaign, isComplete: false };
      }
      return { campaign, isComplete: true };
    },
    onSuccess: ({ campaign }) => storeCampaign(client, campaign),
  });
}
