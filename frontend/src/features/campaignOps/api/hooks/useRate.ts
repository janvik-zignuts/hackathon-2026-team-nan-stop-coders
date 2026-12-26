import { useQueryClient } from '@tanstack/react-query';

import type { RatingInput } from '../../types';
import { reviewQueries } from '../reviewQueries';
import { reviewService } from '../reviewService';
import { useCampaignAction } from './useCampaignAction';

export function useRate(id: string) {
  const queryClient = useQueryClient();
  return useCampaignAction(async (ratings: RatingInput[]) => {
    await reviewService.rate(id, ratings);
    // The marks were hidden until now.
    await queryClient.invalidateQueries({ queryKey: reviewQueries.answers(id).queryKey });
  });
}
