import { useMutation, useQueryClient } from '@tanstack/react-query';

import { reportQueries } from '../reportsQueries';
import { reportsService } from '../reportsService';

export function usePrepareResumeQuestions(applicationId: string) {
  const queryClient = useQueryClient();
  const { queryKey } = reportQueries.resumeQuestions(applicationId);
  return useMutation({
    mutationFn: (replaceEdits: boolean) => reportsService.prepareResumeQuestions(applicationId, replaceEdits),
    onSettled: () => queryClient.invalidateQueries({ queryKey }),
  });
}
