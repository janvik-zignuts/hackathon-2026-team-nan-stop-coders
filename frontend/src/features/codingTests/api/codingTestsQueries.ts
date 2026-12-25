import { queryOptions } from '@tanstack/react-query';

import { codingTestsService } from './codingTestsService';

export const codingTestQueries = {
  all: () => ['codingTests'] as const,

  problems: () =>
    queryOptions({
      queryKey: [...codingTestQueries.all(), 'problems'],
      queryFn: ({ signal }) => codingTestsService.problems({ signal }),
    }),

  problemDetails: () => [...codingTestQueries.all(), 'problem'] as const,

  problem: (id: string) =>
    queryOptions({
      queryKey: [...codingTestQueries.problemDetails(), id],
      queryFn: ({ signal }) => codingTestsService.problem(id, { signal }),
    }),

  test: () =>
    queryOptions({
      queryKey: [...codingTestQueries.all(), 'test'],
      queryFn: ({ signal }) => codingTestsService.test({ signal }),
    }),

  recipients: () =>
    queryOptions({
      queryKey: [...codingTestQueries.all(), 'recipients'],
      queryFn: ({ signal }) => codingTestsService.recipients({ signal }),
    }),

  report: (candidateId: string) =>
    queryOptions({
      queryKey: [...codingTestQueries.all(), 'report', candidateId],
      queryFn: ({ signal }) => codingTestsService.report(candidateId, { signal }),
    }),
};
