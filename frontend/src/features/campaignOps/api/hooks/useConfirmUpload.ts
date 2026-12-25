import type { ImportRow } from '../../types';
import { campaignsService } from '../campaignsService';
import { useCampaignAction } from './useCampaignAction';

export const useConfirmUpload = (id: string) =>
  useCampaignAction(({ jobId, rows }: { jobId: string; rows: ImportRow[] }) =>
    campaignsService.confirmUpload(id, jobId, rows),
  );
