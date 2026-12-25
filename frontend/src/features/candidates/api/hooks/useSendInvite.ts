import { useMutation } from '@tanstack/react-query';

import { candidatesService } from '../candidatesService';
import { useStoreCandidate } from './useStoreCandidate';

export const useSendInvite = () =>
  useMutation({ mutationFn: candidatesService.sendInvite, onSuccess: useStoreCandidate() });
