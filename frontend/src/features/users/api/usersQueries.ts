import { keepPreviousData, queryOptions } from '@tanstack/react-query';

import { usersService, type MemberListParams } from './usersService';

export const userQueries = {
  all: () => ['users'] as const,
  lists: () => [...userQueries.all(), 'list'] as const,

  list: (params: MemberListParams) =>
    queryOptions({
      queryKey: [...userQueries.lists(), params],
      queryFn: ({ signal }) => usersService.list(params, { signal }),
      placeholderData: keepPreviousData,
    }),

  roles: () =>
    queryOptions({
      queryKey: [...userQueries.all(), 'roles'],
      queryFn: ({ signal }) => usersService.roles({ signal }),
    }),
};
