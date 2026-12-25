import { campaignsService } from '../campaignsService';
import { useCampaignAction } from './useCampaignAction';

/** Send true only after the person agreed to lose their changes. */
export const useSuggest = (id: string, jobId: string) =>
  useCampaignAction((replaceEdits: boolean) => campaignsService.suggest(id, jobId, replaceEdits));
