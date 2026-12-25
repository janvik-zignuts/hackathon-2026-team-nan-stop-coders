import { campaignsService } from '../campaignsService';
import { useCampaignAction } from './useCampaignAction';

export const useApproveQuestions = (id: string, jobId: string) =>
  useCampaignAction((ids: string[]) => campaignsService.approveTestQuestions(id, jobId, ids));
