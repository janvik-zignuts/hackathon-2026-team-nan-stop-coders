import { useMutation, useQueryClient } from '@tanstack/react-query';

import { codingTestQueries } from '../codingTestsQueries';
import { codingTestsService } from '../codingTestsService';

export function useSaveCodingTest() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: codingTestsService.saveTest,
    onSuccess: (test) => queryClient.setQueryData(codingTestQueries.test().queryKey, test),
  });
}
