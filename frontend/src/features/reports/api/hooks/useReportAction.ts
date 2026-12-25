import { useMutation, useQueryClient } from '@tanstack/react-query';

import { ANSWERS_KEY } from '../reportsQueries';

/**
 * A change made from the report. It also shows on the profile, the lists and the board, so everything is read again
 * when it is next on the screen. Also after a refusal, which often means that this page is out of date.
 */
export function useReportAction<V, R>(action: (variables: V) => Promise<R>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: action,
    onSettled: () => queryClient.invalidateQueries({ predicate: ({ queryKey }) => queryKey[0] !== ANSWERS_KEY }),
  });
}
