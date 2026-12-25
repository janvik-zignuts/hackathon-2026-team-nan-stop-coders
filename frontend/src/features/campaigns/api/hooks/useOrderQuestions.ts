import { campaignsService } from '../campaignsService';
import { useCampaignAction } from './useCampaignAction';

export const useOrderQuestions = (id: string, jobId: string) =>
  useCampaignAction((ids: string[]) => campaignsService.orderTestQuestions(id, jobId, ids));
