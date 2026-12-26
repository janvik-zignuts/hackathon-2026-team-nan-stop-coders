import { useQueryClient } from '@tanstack/react-query';

import { INTERVIEW_KEY } from '@/lib/interviewKey';

import { candidatePortalService } from '../candidatePortalService';
import { useCandidateAction } from './useCandidateAction';

/** The interview page can hold an earlier call of this person, so nothing old is kept. */
export function useOpenCall() {
  const queryClient = useQueryClient();
  return useCandidateAction(async () => {
    await candidatePortalService.openCall();
    queryClient.removeQueries({ queryKey: INTERVIEW_KEY });
  });
}
