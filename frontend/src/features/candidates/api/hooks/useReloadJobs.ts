import { useQueryClient } from '@tanstack/react-query';

import { ApiError } from '@/lib/api/errors';

import { candidateQueries } from '../candidatesQueries';

/** Loads the open jobs again when the API refuses the chosen one. Pass it as a mutation's `onError`. */
export function useReloadJobs() {
  const queryClient = useQueryClient();
  return (error: Error) => {
    if (error instanceof ApiError && error.fieldErrors.job_id) {
      void queryClient.invalidateQueries({ queryKey: candidateQueries.openJobs().queryKey });
    }
  };
}
