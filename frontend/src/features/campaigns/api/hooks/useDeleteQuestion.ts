import { campaignsService } from '../campaignsService';
import { useCampaignAction } from './useCampaignAction';

export const useDeleteQuestion = () =>
  useCampaignAction(({ id, isTest }: { id: string; isTest: boolean }) =>
    isTest ? campaignsService.deleteTestQuestion(id) : campaignsService.deleteInterviewQuestion(id),
  );
