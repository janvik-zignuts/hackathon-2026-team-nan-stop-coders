import { useMutation, useQueryClient } from '@tanstack/react-query';

import { codingTestQueries } from '../codingTestsQueries';
import { codingTestsService } from '../codingTestsService';

export function useSaveNote() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: codingTestsService.saveNote,
    onSuccess: (report) => queryClient.setQueryData(codingTestQueries.report(report.candidateId).queryKey, report),
  });
}
