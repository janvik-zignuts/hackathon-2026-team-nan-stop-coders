import { useQueryClient } from '@tanstack/react-query';

import { campaignQueries } from '../campaignsQueries';

/**
 * The campaign's version at the moment a change is sent, not when the screen was last drawn. A change that waited
 * for another one, such as "Save steps" pressed while the skills were still saving, would otherwise be refused.
 */
export function useLatestVersion(campaignId: string) {
  const queryClient = useQueryClient();
  return (shown: string) =>
    queryClient.getQueryData(campaignQueries.detail(campaignId).queryKey)?.setup?.updated_at ?? shown;
}
