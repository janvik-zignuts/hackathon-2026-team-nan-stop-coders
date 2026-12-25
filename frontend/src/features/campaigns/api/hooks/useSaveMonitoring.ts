import type { Monitoring } from '../../types';
import { campaignsService } from '../campaignsService';
import { useCampaignChange } from './useCampaignChange';

export const useSaveMonitoring = (id: string) =>
  useCampaignChange((monitoring: Monitoring) => campaignsService.saveMonitoring(id, monitoring));
