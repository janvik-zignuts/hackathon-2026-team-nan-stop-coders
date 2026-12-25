import { campaignsService } from '../campaignsService';
import { useCampaignAction } from './useCampaignAction';

export const useSuggest = (id: string, jobId: string) => useCampaignAction(() => campaignsService.suggest(id, jobId));
