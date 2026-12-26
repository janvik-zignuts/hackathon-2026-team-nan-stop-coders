import { useMutation, useQueryClient } from '@tanstack/react-query';

import { storeCampaign } from '../campaignCache';
import { campaignsService } from '../campaignsService';

/** Makes a new draft with the same setup. The ID of the campaign to copy is the variable. */
export function useCopyCampaign() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: campaignsService.copy,
    onSuccess: (campaign) => storeCampaign(client, campaign),
  });
}
