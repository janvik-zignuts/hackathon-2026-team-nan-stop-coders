import { campaignsService } from '../campaignsService';
import { useCampaignAction } from './useCampaignAction';

export const useDeleteSavedQuestion = () => useCampaignAction(campaignsService.deleteSavedQuestion);
