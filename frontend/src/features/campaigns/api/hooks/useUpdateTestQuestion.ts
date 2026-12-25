import type { TestQuestionUpdate } from '../../types';
import { campaignsService } from '../campaignsService';
import { useCampaignAction } from './useCampaignAction';

export const useUpdateTestQuestion = (id: string) =>
  useCampaignAction((change: TestQuestionUpdate) => campaignsService.updateTestQuestion(id, change));
