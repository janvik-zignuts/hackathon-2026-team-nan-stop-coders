import { useMutation } from '@tanstack/react-query';

import type { CandidateUpdateInput } from '../../types';
import { candidatesService } from '../candidatesService';
import { useReloadJobs } from './useReloadJobs';
import { useStoreCandidate } from './useStoreCandidate';

export const useUpdateCandidate = (id: string) =>
  useMutation({
    mutationFn: (patch: CandidateUpdateInput) => candidatesService.update(id, patch),
    onSuccess: useStoreCandidate(),
    onError: useReloadJobs(),
  });
