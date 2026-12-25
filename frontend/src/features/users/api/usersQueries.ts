import { keepPreviousData, queryOptions } from '@tanstack/react-query';

import { usersService, type InviteListParams, type PageParams } from './usersService';

export const userQueries = {
  all: () => ['users'] as const,
  lists: () => [...userQueries.all(), 'list'] as const,
  invites: () => [...userQueries.all(), 'invites'] as const,
  roles: () => [...userQueries.all(), 'roles'] as const,

  list: (params: PageParams) =>
    queryOptions({
      queryKey: [...userQueries.lists(), params],
      queryFn: ({ signal }) => usersService.list(params, { signal }),
      placeholderData: keepPreviousData,
    }),

  inviteList: (params: InviteListParams) =>
    queryOptions({
      queryKey: [...userQueries.invites(), params],
      queryFn: ({ signal }) => usersService.invites(params, { signal }),
      placeholderData: keepPreviousData,
    }),

  roleList: () =>
    queryOptions({
      queryKey: userQueries.roles(),
      queryFn: ({ signal }) => usersService.roles({ signal }),
    }),

  accessOptions: () =>
    queryOptions({
      queryKey: [...userQueries.all(), 'access-options'],
      queryFn: ({ signal }) => usersService.accessOptions({ signal }),
    }),
};
