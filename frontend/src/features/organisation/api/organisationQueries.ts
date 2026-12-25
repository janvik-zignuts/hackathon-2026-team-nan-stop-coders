import { queryOptions } from '@tanstack/react-query';

import { organisationService } from './organisationService';

export const organisationQueries = {
  all: () => ['organisation'] as const,

  overview: () =>
    queryOptions({
      queryKey: [...organisationQueries.all(), 'overview'],
      queryFn: ({ signal }) => organisationService.overview({ signal }),
    }),
};
