import { useQueryClient } from '@tanstack/react-query';

import { attemptQueries } from '../attemptQueries';

/** For when the server says that the step ended or stopped: its state decides which screen comes next. */
export function useReloadAttempt(id: string) {
  const queryClient = useQueryClient();
  return () => queryClient.invalidateQueries({ queryKey: attemptQueries.attempt(id).queryKey });
}
