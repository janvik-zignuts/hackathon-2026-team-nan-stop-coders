import { keepPreviousData, queryOptions } from '@tanstack/react-query';

import { organisationsService, type OrganisationListParams } from './organisationsService';

export const organisationQueries = {
  all: () => ['organisations'] as const,
  lists: () => [...organisationQueries.all(), 'list'] as const,

  list: (params: OrganisationListParams) =>
    queryOptions({
      queryKey: [...organisationQueries.lists(), params],
      queryFn: ({ signal }) => organisationsService.list(params, { signal }),
      placeholderData: keepPreviousData,
    }),
};
