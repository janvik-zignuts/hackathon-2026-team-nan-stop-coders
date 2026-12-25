import { campaignsService } from '../campaignsService';
import { useCampaignAction } from './useCampaignAction';

export const useApproveQuestion = () => useCampaignAction(campaignsService.approveTestQuestion);
