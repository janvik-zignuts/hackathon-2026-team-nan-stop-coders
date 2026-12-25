import { useMutation } from '@tanstack/react-query';

import type { ImportRow } from '../../types';
import { campaignsService } from '../campaignsService';

/** Adds nobody, so nothing is read again. */
export const useCheckUpload = (id: string) =>
  useMutation({
    mutationFn: ({ jobId, rows }: { jobId: string; rows: ImportRow[] }) =>
      campaignsService.checkUpload(id, jobId, rows),
  });
