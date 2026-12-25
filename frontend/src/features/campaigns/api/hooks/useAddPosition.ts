import { useAddPositionMutation } from '../campaignCache';
import { campaignsService } from '../campaignsService';

/** The variable is the ID of the position to copy. */
export const useDuplicatePosition = (id: string) =>
  useAddPositionMutation(id, (jobId: string, updated_at) =>
    campaignsService.duplicatePosition(id, jobId, { updated_at }),
  );
