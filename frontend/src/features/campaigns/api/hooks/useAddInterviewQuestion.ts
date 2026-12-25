import type { InterviewQuestionInput } from '../../types';
import { campaignsService } from '../campaignsService';
import { useCampaignAction } from './useCampaignAction';

export const useAddInterviewQuestion = (id: string) =>
  useCampaignAction((question: InterviewQuestionInput) => campaignsService.addInterviewQuestion(id, question));
