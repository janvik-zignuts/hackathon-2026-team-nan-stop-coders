import type { ApprovalPart, Campaign } from '../types';
import { campaignsService } from './campaignsService';

/**
 * What a person wrote themselves needs no second step to approve it, but the server still asks for the approval
 * before publishing. So saving approves it in the same go. What AI wrote is approved by hand, after reading it.
 */
export async function withApproval(save: Promise<Campaign>, part: ApprovalPart, jobId?: string): Promise<Campaign> {
  const saved = await save;
  if (!saved.setup) return saved;
  try {
    return await campaignsService.approve(saved.id, part, saved.setup.updated_at, jobId);
  } catch {
    // The save itself worked. The screen then shows that this part is not ready yet.
    return saved;
  }
}
