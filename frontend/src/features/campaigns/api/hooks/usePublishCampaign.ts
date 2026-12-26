import { useCampaignMutation } from '../campaignCache';
import { campaignsService } from '../campaignsService';

export const usePublishCampaign = (id: string) => useCampaignMutation(id, () => campaignsService.publish(id));
