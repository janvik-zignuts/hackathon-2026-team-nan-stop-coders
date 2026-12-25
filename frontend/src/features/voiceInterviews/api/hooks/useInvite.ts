import { useMutation, useQueryClient } from '@tanstack/react-query';

import type { InvitationInput } from '../../types';
import { voiceInterviewQueries } from '../voiceInterviewQueries';
import { voiceInterviewsService } from '../voiceInterviewsService';

export function useInvite(applicationId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: InvitationInput) => voiceInterviewsService.invite(applicationId, input),
    // The page shows the link at once, without asking for it.
    onSuccess: ({ invitation, url, code }) =>
      queryClient.setQueryData(voiceInterviewQueries.invitationLink(applicationId, invitation.id).queryKey, {
        link: { url, code },
        unavailable_reason: null,
      }),
    // Also after a refusal: the interview may have started meanwhile. A new invitation also closes a stopped try.
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: voiceInterviewQueries.invitation(applicationId).queryKey });
      void queryClient.invalidateQueries({ queryKey: voiceInterviewQueries.list(applicationId).queryKey });
    },
  });
}
