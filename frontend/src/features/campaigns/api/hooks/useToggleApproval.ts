import type { ApprovalPart } from '../../types';
import { campaignsService } from '../campaignsService';
import { useCampaignChange } from './useCampaignChange';
import { useLatestVersion } from './useLatestVersion';

export function useToggleApproval(id: string, part: ApprovalPart, updatedAt: string, jobId?: string) {
  const latest = useLatestVersion(id);
  return useCampaignChange((isApproved: boolean) =>
    (isApproved ? campaignsService.reopen : campaignsService.approve)(id, part, latest(updatedAt), jobId),
  );
}
