import { useCampaignMutation } from '../campaignCache';
import { campaignsService } from '../campaignsService';

export const useChangeCampaignStatus = (id: string) =>
  useCampaignMutation(id, (status: 'published' | 'paused' | 'closed') => campaignsService.setStatus(id, status));
