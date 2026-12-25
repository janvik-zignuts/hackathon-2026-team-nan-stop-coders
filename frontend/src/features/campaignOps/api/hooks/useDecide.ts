import type { DecisionInput } from '../../types';
import { campaignsService } from '../campaignsService';
import { useCampaignAction } from './useCampaignAction';

export const useDecide = (id: string) =>
  useCampaignAction((decision: DecisionInput) => campaignsService.decide(id, decision));
