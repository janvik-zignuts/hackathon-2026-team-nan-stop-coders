import { useMutation, useQueryClient } from '@tanstack/react-query';

import { voiceInterviewQueries } from '../voiceInterviewQueries';
import { voiceInterviewsService } from '../voiceInterviewsService';

export function useRevokeInvitation(applicationId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => voiceInterviewsService.revokeInvitation(applicationId),
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: voiceInterviewQueries.invitation(applicationId).queryKey }),
  });
}
