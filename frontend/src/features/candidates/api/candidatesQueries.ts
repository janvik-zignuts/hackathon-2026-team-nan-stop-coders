import { keepPreviousData, queryOptions } from '@tanstack/react-query';

import type { CandidateFilters } from '../searchParams';
import { candidatesService } from './candidatesService';

export const candidateQueries = {
  all: () => ['candidates'] as const,
  lists: () => [...candidateQueries.all(), 'list'] as const,

  list: (filters: CandidateFilters) =>
    queryOptions({
      queryKey: [...candidateQueries.lists(), filters],
      queryFn: ({ signal }) => candidatesService.list(filters, { signal }),
      placeholderData: keepPreviousData,
    }),

  detail: (id: string) =>
    queryOptions({
      queryKey: [...candidateQueries.all(), 'detail', id],
      queryFn: ({ signal }) => candidatesService.detail(id, { signal }),
    }),

  inviteSetup: (id: string) =>
    queryOptions({
      queryKey: [...candidateQueries.all(), 'invite', id],
      queryFn: ({ signal }) => candidatesService.inviteSetup(id, { signal }),
    }),

  screenSetup: (id: string) =>
    queryOptions({
      queryKey: [...candidateQueries.all(), 'screens', id],
      queryFn: ({ signal }) => candidatesService.screenSetup(id, { signal }),
    }),

  openJobs: () =>
    queryOptions({
      queryKey: [...candidateQueries.all(), 'openJobs'],
      queryFn: ({ signal }) => candidatesService.openJobs({ signal }),
    }),
};
