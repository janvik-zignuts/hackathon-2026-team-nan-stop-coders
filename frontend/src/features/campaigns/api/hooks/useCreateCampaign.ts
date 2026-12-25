import { campaignsService } from '../campaignsService';
import { useCampaignChange } from './useCampaignChange';

export const useCreateCampaign = () => useCampaignChange(campaignsService.create);
