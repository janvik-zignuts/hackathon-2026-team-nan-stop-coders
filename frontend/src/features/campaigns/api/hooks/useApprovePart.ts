import type { ApprovalPart } from '../../types';
import { useCampaignMutation } from '../campaignCache';
import { campaignsService } from '../campaignsService';

export const useApprovePart = (id: string) =>
  useCampaignMutation(id, ({ part, jobId }: { part: ApprovalPart; jobId: string | null }, updated_at) =>
    campaignsService.approve(id, part, jobId, { updated_at }),
  );
