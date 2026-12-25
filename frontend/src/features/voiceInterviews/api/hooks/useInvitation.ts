import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useRef } from 'react';

import { voiceInterviewQueries } from '../voiceInterviewQueries';

/** Follows the invitation, and reads the interviews again when the candidate joins or the interview ends. */
export function useInvitation(applicationId: string) {
  const queryClient = useQueryClient();
  const invitation = useQuery(voiceInterviewQueries.invitation(applicationId));
  const state = invitation.data?.state;
  const previousState = useRef(state);

  useEffect(() => {
    const hasChanged = previousState.current !== undefined && previousState.current !== state;
    previousState.current = state;
    // Before the candidate joins there is no interview to read.
    if (hasChanged && (state === 'running' || state === 'stopped' || state === 'finished')) {
      void queryClient.invalidateQueries({ queryKey: voiceInterviewQueries.list(applicationId).queryKey });
    }
  }, [state, applicationId, queryClient]);

  return invitation;
}
