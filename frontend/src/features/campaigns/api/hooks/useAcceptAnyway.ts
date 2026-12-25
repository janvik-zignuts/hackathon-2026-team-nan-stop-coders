import { reviewService } from '../reviewService';
import { useCampaignAction } from './useCampaignAction';

export const useAcceptAnyway = (id: string) =>
  useCampaignAction((reason: string) => reviewService.acceptAnyway(id, reason));
