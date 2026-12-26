import { queryOptions } from '@tanstack/react-query';

import { attemptQueries } from './attemptQueries';
import { workTaskService } from './workTaskService';

export const workTaskQueries = {
  /** Read once for each visit, like `attemptQueries.attempt`: afterwards the screen holds the newer work. */
  one: (attemptId: string) =>
    queryOptions({
      queryKey: [...attemptQueries.all(), 'workTask', attemptId],
      queryFn: ({ signal }) => workTaskService.get(attemptId, { signal }),
      staleTime: Infinity,
      gcTime: 0,
      meta: { isCandidate: true },
    }),
};
