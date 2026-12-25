import type { InterviewQuestionInput } from '../../types';
import { campaignsService } from '../campaignsService';
import { useCampaignAction } from './useCampaignAction';

export const useUpdateInterviewQuestion = (id: string) =>
  useCampaignAction((change: Partial<InterviewQuestionInput>) => campaignsService.updateInterviewQuestion(id, change));
