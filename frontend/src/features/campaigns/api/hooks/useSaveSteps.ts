import type { RoundInput } from '../../types';
import { useCampaignMutation } from '../campaignCache';
import { campaignsService } from '../campaignsService';

export const useSaveSteps = (id: string) =>
  useCampaignMutation(id, ({ jobId, steps }: { jobId: string; steps: RoundInput[] }, updated_at) =>
    campaignsService.saveSteps(id, jobId, { updated_at, steps }),
  );
