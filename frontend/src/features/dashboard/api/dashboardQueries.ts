import { keepPreviousData, queryOptions } from '@tanstack/react-query';

import type { AnalyticsFilters } from '@/lib/analyticsFilters';

import { dashboardService } from './dashboardService';

export const dashboardQueries = {
  all: () => ['dashboard'] as const,

  summary: (filters: AnalyticsFilters) =>
    queryOptions({
      queryKey: [...dashboardQueries.all(), 'summary', filters],
      queryFn: ({ signal }) => dashboardService.summary(filters, { signal }),
      placeholderData: keepPreviousData,
      // Coming back from a candidate, that person must no longer be waiting.
      staleTime: 0,
    }),

  jobs: () =>
    queryOptions({
      queryKey: [...dashboardQueries.all(), 'jobs'],
      queryFn: ({ signal }) => dashboardService.jobs({ signal }),
    }),
};
