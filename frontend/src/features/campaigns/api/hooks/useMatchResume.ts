import { reviewService } from '../reviewService';
import { useCampaignAction } from './useCampaignAction';

export const useMatchResume = (id: string) => useCampaignAction(() => reviewService.matchResume(id));
