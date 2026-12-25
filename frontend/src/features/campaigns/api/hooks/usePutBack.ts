import { reviewService } from '../reviewService';
import { useCampaignAction } from './useCampaignAction';

export const usePutBack = (id: string) => useCampaignAction((stepId: string) => reviewService.putBack(id, stepId));
