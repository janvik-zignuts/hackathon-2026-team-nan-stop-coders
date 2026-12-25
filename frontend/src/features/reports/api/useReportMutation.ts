import { useMutation, useQueryClient } from '@tanstack/react-query';

import { refreshReport } from './reportsQueries';

/** A change to one application. `withAnswers` when it changes what the Answers tab shows. */
export function useReportMutation<Variables, Result>(
  applicationId: string,
  mutationFn: (variables: Variables) => Promise<Result>,
  { withAnswers = false }: { withAnswers?: boolean } = {},
) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn,
    // Also after an error: a 409 means that someone else was first and the screen is out of date.
    onSettled: () => refreshReport(queryClient, applicationId, withAnswers),
  });
}
