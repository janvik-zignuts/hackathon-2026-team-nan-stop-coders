import type { Rules } from '../../types';
import { useCampaignMutation } from '../campaignCache';
import { campaignsService } from '../campaignsService';

export const useSaveRules = (id: string) =>
  useCampaignMutation(id, (rules: Rules, updated_at) => campaignsService.saveRules(id, { updated_at, ...rules }));
