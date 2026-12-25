import { keepPreviousData, queryOptions, skipToken } from '@tanstack/react-query';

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

  // null means the edit dialog is closed, so no request is sent.
  detail: (id: string | null) =>
    queryOptions({
      queryKey: [...organisationQueries.all(), 'detail', id],
      queryFn: id === null ? skipToken : ({ signal }) => organisationsService.get(id, { signal }),
    }),
};
