import { useQueryClient } from '@tanstack/react-query';

import { attemptQueries } from '../attemptQueries';
import { attemptService } from '../attemptService';
import { useCandidateAction } from './useCandidateAction';

/** `beforeSubmit` saves the last answer and sends the waiting warnings: neither is possible afterwards. */
export function useSubmitAttempt(id: string, beforeSubmit: () => Promise<unknown>) {
  const queryClient = useQueryClient();
  return useCandidateAction(async () => {
    await beforeSubmit();
    await attemptService.submit(id);
    // The attempt now says "submitted", which opens the last screens.
    await queryClient.invalidateQueries({ queryKey: attemptQueries.attempt(id).queryKey });
  });
}
