import { queryOptions } from '@tanstack/react-query';

import { reportsService } from './reportsService';

export const reportQueries = {
  all: () => ['reports'] as const,

  detail: (candidateId: string) =>
    queryOptions({
      queryKey: [...reportQueries.all(), 'detail', candidateId],
      queryFn: ({ signal }) => reportsService.detail(candidateId, { signal }),
    }),

  transcript: (candidateId: string) =>
    queryOptions({
      queryKey: [...reportQueries.all(), 'transcript', candidateId],
      queryFn: ({ signal }) => reportsService.transcript(candidateId, { signal }),
    }),

  comparison: () =>
    queryOptions({
      queryKey: [...reportQueries.all(), 'comparison'],
      queryFn: ({ signal }) => reportsService.comparison({ signal }),
    }),
};
