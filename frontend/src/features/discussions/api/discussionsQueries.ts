import { queryOptions } from '@tanstack/react-query';

import { discussionsService } from './discussionsService';

export const discussionQueries = {
  all: () => ['discussions'] as const,

  setup: () =>
    queryOptions({
      queryKey: [...discussionQueries.all(), 'setup'],
      queryFn: ({ signal }) => discussionsService.setup({ signal }),
    }),
};
