import { useMutation } from '@tanstack/react-query';

import { candidatesService } from '../candidatesService';
import { useReloadJobs } from './useReloadJobs';
import { useStoreCandidate } from './useStoreCandidate';

export const useCreateCandidate = () =>
  useMutation({ mutationFn: candidatesService.create, onSuccess: useStoreCandidate(), onError: useReloadJobs() });
