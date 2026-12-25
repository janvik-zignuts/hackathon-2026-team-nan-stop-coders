import { campaignsService } from '../campaignsService';
import { useCampaignChange } from './useCampaignChange';

export const useCopyCampaign = () => useCampaignChange(campaignsService.copy);
