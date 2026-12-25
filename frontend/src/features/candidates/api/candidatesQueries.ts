import { keepPreviousData, queryOptions } from '@tanstack/react-query';

import { candidatesService, type CandidateListParams } from './candidatesService';

export const candidateQueries = {
  all: () => ['candidates'] as const,
  lists: () => [...candidateQueries.all(), 'list'] as const,

  list: (params: CandidateListParams) =>
    queryOptions({
      queryKey: [...candidateQueries.lists(), params],
      queryFn: ({ signal }) => candidatesService.list(params, { signal }),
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
