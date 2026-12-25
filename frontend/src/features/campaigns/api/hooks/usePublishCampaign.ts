import { campaignsService } from '../campaignsService';
import { useCampaignChange } from './useCampaignChange';

export const usePublishCampaign = () => useCampaignChange(campaignsService.publish);
