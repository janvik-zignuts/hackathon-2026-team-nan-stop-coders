import { queryOptions, type QueryClient } from '@tanstack/react-query';

import { PLATFORM_KEYS } from '@/lib/platform/queryKeys';

import { interviewersService } from './interviewersService';

export const interviewerQueries = {
  list: () =>
    queryOptions({
      queryKey: [...PLATFORM_KEYS.interviewers, 'list'],
      queryFn: ({ signal }) => interviewersService.list({ signal }),
    }),
};

/** After any change, also after a refused one: a 404 or 409 means that the list is out of date. */
export const refreshInterviewers = (queryClient: QueryClient) =>
  Promise.all([
    queryClient.invalidateQueries({ queryKey: PLATFORM_KEYS.interviewers }),
    queryClient.invalidateQueries({ queryKey: PLATFORM_KEYS.audit }),
  ]);
