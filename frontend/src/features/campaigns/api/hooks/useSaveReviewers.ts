import { campaignsService } from '../campaignsService';
import { useCampaignChange } from './useCampaignChange';

export const useSaveReviewers = (id: string) =>
  useCampaignChange((userIds: string[]) => campaignsService.saveReviewers(id, userIds));
