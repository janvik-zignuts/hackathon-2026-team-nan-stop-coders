import { queryOptions } from '@tanstack/react-query';

import { jobsService } from './jobsService';

export const jobQueries = {
  all: () => ['jobs'] as const,

  list: () =>
    queryOptions({
      queryKey: [...jobQueries.all(), 'list'],
      queryFn: ({ signal }) => jobsService.list({ signal }),
    }),

  detail: (id: string) =>
    queryOptions({
      queryKey: [...jobQueries.all(), 'detail', id],
      queryFn: ({ signal }) => jobsService.detail(id, { signal }),
    }),

  fields: () =>
    queryOptions({
      queryKey: [...jobQueries.all(), 'fields'],
      queryFn: ({ signal }) => jobsService.fields({ signal }),
      staleTime: Infinity,
    }),
};
