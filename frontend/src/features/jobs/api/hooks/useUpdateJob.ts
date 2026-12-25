import { useMutation, useQueryClient } from '@tanstack/react-query';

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
      return queryClient.invalidateQueries({ queryKey: jobQueries.lists() });
    },
  });
}
