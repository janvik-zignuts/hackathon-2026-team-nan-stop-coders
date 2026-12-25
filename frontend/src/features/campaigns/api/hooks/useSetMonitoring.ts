import type { Monitoring } from '../../types';
import { useCampaignMutation } from '../campaignCache';
import { campaignsService } from '../campaignsService';

export const useSetMonitoring = (id: string) =>
  useCampaignMutation(id, (monitoring: Monitoring) => campaignsService.setMonitoring(id, monitoring));
