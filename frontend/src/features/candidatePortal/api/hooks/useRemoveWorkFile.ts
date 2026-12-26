import { useMutation, useQueryClient } from '@tanstack/react-query';

import { workTaskQueries } from '../workTaskQueries';
import { workTaskService } from '../workTaskService';

export function useRemoveWorkFile(attemptId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (fileId: string) => workTaskService.removeFile(attemptId, fileId),
    onSuccess: (_, fileId) =>
      queryClient.setQueryData(
        workTaskQueries.one(attemptId).queryKey,
        (task) => task && { ...task, work: { ...task.work, files: task.work.files.filter(({ id }) => id !== fileId) } },
      ),
    meta: { isCandidate: true },
  });
}
