import { useQueryClient } from '@tanstack/react-query';

import { CAMPAIGN_KEYS } from '@/lib/campaigns/keys';

/** After people were added or decided about: every screen that shows or counts them. Waits only for this one. */
export function useReloadPeople(campaignId: string) {
  const queryClient = useQueryClient();
  return () => {
    for (const queryKey of [
      CAMPAIGN_KEYS.results(campaignId),
      // Says whether a position can still change, which ends with the first person.
      CAMPAIGN_KEYS.detail(campaignId),
      CAMPAIGN_KEYS.lists,
      CAMPAIGN_KEYS.candidates,
      CAMPAIGN_KEYS.dashboard,
    ]) {
      void queryClient.invalidateQueries({ queryKey });
    }
    return queryClient.invalidateQueries({ queryKey: CAMPAIGN_KEYS.people(campaignId) });
  };
}
