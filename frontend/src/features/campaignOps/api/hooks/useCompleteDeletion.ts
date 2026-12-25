import { reviewService } from '../reviewService';
import { useCampaignAction } from './useCampaignAction';

export const useCompleteDeletion = () => useCampaignAction(reviewService.completeDeletion);
