import { useCampaignMutation } from '../campaignCache';
import { campaignsService } from '../campaignsService';

export const useSetReviewers = (id: string) =>
  useCampaignMutation(id, (userIds: string[]) => campaignsService.setReviewers(id, userIds));
