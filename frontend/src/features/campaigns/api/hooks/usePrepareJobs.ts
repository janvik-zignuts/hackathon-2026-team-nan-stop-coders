import { campaignsService } from '../campaignsService';
import { useCampaignAction } from './useCampaignAction';

/** AI writes the test and the interview of these jobs in the background. Asking twice starts it once. */
export const usePrepareJobs = (id: string) =>
  useCampaignAction((jobIds: string[]) => Promise.all(jobIds.map((jobId) => campaignsService.prepare(id, jobId))));
