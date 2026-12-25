import type { BulkInput } from '../../types';
import { campaignsService } from '../campaignsService';
import { useCampaignAction } from './useCampaignAction';

export const useDecideMany = (id: string) =>
  useCampaignAction((input: BulkInput) => campaignsService.decideMany(id, input));
