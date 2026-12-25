import { keepPreviousData, queryOptions, skipToken } from '@tanstack/react-query';

import { organisationsService, type OrganisationListParams, type TransactionParams } from './organisationsService';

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

  credits: (id: string) =>
    queryOptions({
      queryKey: [...organisationQueries.all(), 'credits', id],
      queryFn: ({ signal }) => organisationsService.credits(id, { signal }),
    }),

  transactions: (id: string, params: TransactionParams) =>
    queryOptions({
      queryKey: [...organisationQueries.all(), 'transactions', id, params],
      queryFn: ({ signal }) => organisationsService.creditTransactions(id, params, { signal }),
      placeholderData: keepPreviousData,
    }),
};
