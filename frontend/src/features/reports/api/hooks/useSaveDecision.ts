import { useMutation, useQueryClient } from '@tanstack/react-query';

import { reportQueries } from '../reportsQueries';
import { reportsService } from '../reportsService';

export function useSaveDecision() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: reportsService.saveDecision,
    onSuccess: (report) => queryClient.setQueryData(reportQueries.detail(report.candidateId).queryKey, report),
  });
}
