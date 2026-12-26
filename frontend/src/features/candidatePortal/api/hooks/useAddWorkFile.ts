import { useMutation, useQueryClient } from '@tanstack/react-query';

import { workTaskQueries } from '../workTaskQueries';
import { workTaskService } from '../workTaskService';

export function useAddWorkFile(attemptId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (file: File) => workTaskService.addFile(attemptId, file),
    // Not read again: the text on the screen is newer than the saved one.
    onSuccess: (file) =>
      queryClient.setQueryData(
        workTaskQueries.one(attemptId).queryKey,
        (task) => task && { ...task, work: { ...task.work, files: [...task.work.files, file] } },
      ),
    meta: { isCandidate: true },
  });
}
