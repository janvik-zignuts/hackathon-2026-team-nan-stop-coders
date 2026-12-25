import { useMutation, useQueryClient } from '@tanstack/react-query';

import { codingTestQueries } from '../codingTestsQueries';
import { codingTestsService } from '../codingTestsService';

export function useAddQuestion() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: codingTestsService.addQuestion,
    onSuccess: (report) => queryClient.setQueryData(codingTestQueries.report(report.candidateId).queryKey, report),
  });
}
