import { campaignsService } from '../campaignsService';
import { useCampaignAction } from './useCampaignAction';

export const useSaveQuestion = () => useCampaignAction(campaignsService.saveQuestion);
