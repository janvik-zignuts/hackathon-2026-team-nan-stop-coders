import { useMutation } from '@tanstack/react-query';

import type { CandidateInput } from '../../schema';
import { candidatesService } from '../candidatesService';
import { useStoreCandidate } from './useStoreCandidate';

export const useUpdateCandidate = (id: string) =>
  useMutation({
    mutationFn: (input: CandidateInput) => candidatesService.update(id, input),
    onSuccess: useStoreCandidate(),
  });
