import { useMutation, useQueryClient } from '@tanstack/react-query';

import { CAMPAIGN_KEYS } from '@/lib/campaigns/keys';

import type { BulkDecisionInput } from '../../types';
import { campaignPeopleService } from '../campaignPeopleService';
import { useReloadPeople } from './useReloadPeople';

export function useDecideForPeople(campaignId: string) {
  const queryClient = useQueryClient();
  const reloadPeople = useReloadPeople(campaignId);
  return useMutation({
    mutationFn: (input: BulkDecisionInput) => campaignPeopleService.decide(campaignId, input),
    // Also after an error: some people may be handled when the connection is lost.
    onSettled: (_result, _error, { ids }) => {
      for (const id of ids) void queryClient.invalidateQueries({ queryKey: CAMPAIGN_KEYS.application(id) });
      return reloadPeople();
    },
  });
}
