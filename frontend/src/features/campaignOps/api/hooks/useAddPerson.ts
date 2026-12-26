import type { PersonRow } from '../../types';
import { campaignsService } from '../campaignsService';
import { useCampaignAction } from './useCampaignAction';

export const useAddPerson = (id: string) =>
  useCampaignAction(({ jobId, ...row }: PersonRow & { jobId: string }) => campaignsService.addPerson(id, jobId, row));
