import type { TimeWindow } from '../../types';
import { reviewService } from '../reviewService';
import { useCampaignAction } from './useCampaignAction';

export const useOfferSecondTry = (id: string) =>
  useCampaignAction(({ stepId, window }: { stepId: string; window?: TimeWindow }) =>
    reviewService.offerSecondTry(id, stepId, window),
  );
