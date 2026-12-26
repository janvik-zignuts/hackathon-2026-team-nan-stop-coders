import type { DecisionInput } from '../../types';
import { campaignsService } from '../campaignsService';
import { trySetProctoring } from '../trySetProctoring';
import { useCampaignAction } from './useCampaignAction';

export const useDecide = (id: string) =>
  useCampaignAction(async ({ isProctored, ...decision }: DecisionInput & { isProctored?: boolean }) => {
    await campaignsService.decide(id, decision);
    return { isProctoringSaved: await trySetProctoring(id, isProctored) };
  });
