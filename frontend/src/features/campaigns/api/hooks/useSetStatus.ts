import type { CampaignStatus } from '../../types';
import { campaignsService } from '../campaignsService';
import { useCampaignChange } from './useCampaignChange';

export const useSetStatus = (id: string) =>
  useCampaignChange((status: CampaignStatus) => campaignsService.setStatus(id, status));
