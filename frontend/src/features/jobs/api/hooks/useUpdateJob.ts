import { useMutation, useQueryClient } from '@tanstack/react-query';

import { CAMPAIGN_KEYS } from '@/lib/campaigns/keys';

import type { JobUpdatePatch } from '../../types';
import { jobQueries } from '../jobsQueries';
import { jobsService } from '../jobsService';

type Variables = { id: string; patch: JobUpdatePatch };

export function useUpdateJob() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, patch }: Variables) => jobsService.update(id, patch),
    onSuccess: (job) => {
      queryClient.setQueryData(jobQueries.detail(job.id).queryKey, job);
      // Campaigns show the details of their openings.
      void queryClient.invalidateQueries({ queryKey: CAMPAIGN_KEYS.details });
      void queryClient.invalidateQueries({ queryKey: CAMPAIGN_KEYS.lists });
      // Also what campaigns read of this opening.
      return queryClient.invalidateQueries({ queryKey: jobQueries.all() });
    },
  });
}
