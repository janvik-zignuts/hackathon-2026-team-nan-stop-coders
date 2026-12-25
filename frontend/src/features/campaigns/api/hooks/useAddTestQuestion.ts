import type { TestQuestionInput } from '../../types';
import { campaignsService } from '../campaignsService';
import { useCampaignAction } from './useCampaignAction';

export const useAddTestQuestion = (id: string) =>
  useCampaignAction((question: TestQuestionInput) => campaignsService.addTestQuestion(id, question));
