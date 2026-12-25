import { queryOptions } from '@tanstack/react-query';

import { PLATFORM_KEYS } from '@/lib/platform/queryKeys';

import { overviewService } from './overviewService';

export const overviewQueries = {
  get: () =>
    queryOptions({
      queryKey: PLATFORM_KEYS.overview,
      queryFn: ({ signal }) => overviewService.get({ signal }),
    }),
};
