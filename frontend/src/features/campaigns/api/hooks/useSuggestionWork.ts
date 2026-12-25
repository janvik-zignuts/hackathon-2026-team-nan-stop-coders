import { useQueryClient } from '@tanstack/react-query';
import { useEffect } from 'react';

import { campaignQueries } from '../campaignsQueries';
import { useBackgroundJob } from './useBackgroundJob';

/** Follows AI work, and reads the campaign again when it ends. */
export function useSuggestionWork(jobId: string | null) {
  const queryClient = useQueryClient();
  const work = useBackgroundJob(jobId);
  const status = work.data?.status;

  useEffect(() => {
    if (status === 'done' || status === 'failed') {
      void queryClient.invalidateQueries({ queryKey: campaignQueries.all() });
    }
  }, [status, queryClient]);

  return work;
}
