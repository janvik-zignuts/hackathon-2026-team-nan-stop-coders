import { useMutation, useQueryClient } from '@tanstack/react-query';

import { codingTestQueries } from '../codingTestsQueries';
import { codingTestsService } from '../codingTestsService';

/** Shows the new choice at once, and puts the old one back when saving fails. */
export function useSetTestProblems() {
  const queryClient = useQueryClient();
  const { queryKey } = codingTestQueries.test();
  return useMutation({
    mutationFn: codingTestsService.setTestProblems,
    // One at a time, so quick clicks are saved in the order they were made.
    scope: { id: 'coding-test-problems' },
    onMutate: async (problemIds) => {
      await queryClient.cancelQueries({ queryKey });
      const previous = queryClient.getQueryData(queryKey);
      queryClient.setQueryData(queryKey, (test) => test && { ...test, problemIds });
      return { previous };
    },
    onError: (_error, _problemIds, context) => queryClient.setQueryData(queryKey, context?.previous),
    // How often a problem is used is part of the problem.
    onSuccess: () => queryClient.invalidateQueries({ queryKey: codingTestQueries.problemDetails() }),
  });
}
