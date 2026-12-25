import { reviewService } from '../reviewService';
import { useCampaignAction } from './useCampaignAction';

export const useResendMessage = () => useCampaignAction(reviewService.resendMessage);
