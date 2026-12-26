import { useAddPositionMutation, useCampaignMutation } from '../campaignCache';
import { campaignsService } from '../campaignsService';

/** The variable is the ID of an opening that is ready. */
export const useAddPosition = (id: string) =>
  useAddPositionMutation(id, (job_id: string, updated_at) =>
    campaignsService.addFromOpening(id, { job_id, updated_at }),
  );

/** Copies the newest setup of the opening into the draft again. The variable is the ID of the position. */
export const useSyncPosition = (id: string) =>
  useCampaignMutation(id, (jobId: string, updated_at) => campaignsService.syncPosition(id, jobId, { updated_at }));
