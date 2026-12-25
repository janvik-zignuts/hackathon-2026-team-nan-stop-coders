import type { CampaignUpdate } from '../../types';
import { campaignsService } from '../campaignsService';
import { useCampaignChange } from './useCampaignChange';
import { useLatestVersion } from './useLatestVersion';

export function useUpdateCampaign(id: string) {
  const latest = useLatestVersion(id);
  return useCampaignChange((body: CampaignUpdate) =>
    campaignsService.update(id, { ...body, updated_at: latest(body.updated_at) }),
  );
}
