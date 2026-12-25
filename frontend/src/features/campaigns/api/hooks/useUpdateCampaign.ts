import type { CampaignChanges } from '../../types';
import { useCampaignMutation } from '../campaignCache';
import { campaignsService } from '../campaignsService';

export const useUpdateCampaign = (id: string) =>
  useCampaignMutation(id, (changes: CampaignChanges, updated_at) =>
    campaignsService.update(id, { updated_at, ...changes }),
  );
