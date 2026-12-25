import { keepPreviousData, queryOptions } from '@tanstack/react-query';

import type { CandidateListQuery } from '../types';
import { candidatesService } from './candidatesService';

export const candidateQueries = {
  all: () => ['candidates'] as const,
  lists: () => [...candidateQueries.all(), 'list'] as const,

  list: (query: CandidateListQuery) =>
    queryOptions({
      queryKey: [...candidateQueries.lists(), query],
      queryFn: ({ signal }) => candidatesService.list(query, { signal }),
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
