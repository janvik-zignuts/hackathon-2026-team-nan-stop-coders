import { campaignsService } from '../campaignsService';
import { useCampaignAction } from './useCampaignAction';

export const useAddFromSaved = (id: string, jobId: string) =>
  useCampaignAction(({ ids, skillId }: { ids: string[]; skillId?: string }) =>
    campaignsService.addFromSaved(id, jobId, ids, skillId),
  );
