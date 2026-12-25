import { useMutation, useQueryClient } from '@tanstack/react-query';

import type { InvitationInput } from '../../types';
import { voiceInterviewQueries } from '../voiceInterviewQueries';
import { voiceInterviewsService } from '../voiceInterviewsService';

export function useInvite(applicationId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: InvitationInput) => voiceInterviewsService.invite(applicationId, input),
    // Also after a refusal: the interview may have started meanwhile. A new invitation also closes a stopped try.
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: voiceInterviewQueries.invitation(applicationId).queryKey });
      void queryClient.invalidateQueries({ queryKey: voiceInterviewQueries.list(applicationId).queryKey });
    },
    // The answer holds the link and the code, so it is not kept after the pop-up closes.
    gcTime: 0,
  });
}
