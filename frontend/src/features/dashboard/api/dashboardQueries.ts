import { queryOptions } from '@tanstack/react-query';

import { dashboardService } from './dashboardService';

export const dashboardQueries = {
  all: () => ['dashboard'] as const,

  summary: () =>
    queryOptions({
      queryKey: [...dashboardQueries.all(), 'summary'],
      queryFn: ({ signal }) => dashboardService.summary({ signal }),
    }),
};
