import { useMutation } from '@tanstack/react-query';

import { candidatesService } from '../candidatesService';
import { useStoreCandidate } from './useStoreCandidate';

export const useStartInterview = () =>
  useMutation({ mutationFn: candidatesService.startInterview, onSuccess: useStoreCandidate() });
