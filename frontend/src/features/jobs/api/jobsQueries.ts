import { keepPreviousData, queryOptions } from '@tanstack/react-query';

import { jobsService, type JobListParams } from './jobsService';

export const jobQueries = {
  all: () => ['jobs'] as const,

  list: (params: JobListParams) =>
    queryOptions({
      queryKey: [...jobQueries.all(), 'list', params],
      queryFn: ({ signal }) => jobsService.list(params, { signal }),
      placeholderData: keepPreviousData,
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
