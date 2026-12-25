import { keepPreviousData, queryOptions, skipToken } from '@tanstack/react-query';

import { DEFAULT_PAGE_SIZE } from '@/lib/pagination';

import type { JobListQuery } from '../types';
import { jobsService } from './jobsService';

const toListQuery = (filters: JobListQuery) => ({
  search: filters.search?.trim() ?? '',
  status: filters.status,
  page: filters.page ?? 1,
  page_size: filters.page_size ?? DEFAULT_PAGE_SIZE,
});

export const jobQueries = {
  all: () => ['jobs'] as const,
  lists: () => [...jobQueries.all(), 'list'] as const,

  list: (filters: JobListQuery) => {
    const query = toListQuery(filters);
    return queryOptions({
      queryKey: [...jobQueries.lists(), query],
      queryFn: ({ signal }) => jobsService.list(query, { signal }),
      placeholderData: keepPreviousData, // keeps the old page visible while the next loads
    });
  },

  // null means nothing is selected yet, so no request is sent.
  detail: (id: string | null) =>
    queryOptions({
      queryKey: [...jobQueries.all(), 'detail', id],
      queryFn: id === null ? skipToken : ({ signal }) => jobsService.detail(id, { signal }),
    }),
};
