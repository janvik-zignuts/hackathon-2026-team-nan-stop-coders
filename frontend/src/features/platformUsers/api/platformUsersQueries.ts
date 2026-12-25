import { keepPreviousData, queryOptions, skipToken } from '@tanstack/react-query';

import { PLATFORM_KEYS } from '@/lib/platform/queryKeys';

import { platformUsersService, type UserListParams } from './platformUsersService';

export const platformUserQueries = {
  list: (params: UserListParams) =>
    queryOptions({
      queryKey: [...PLATFORM_KEYS.users, 'list', params],
      queryFn: ({ signal }) => platformUsersService.list(params, { signal }),
      placeholderData: keepPreviousData,
    }),

  // null means the details are closed, so no request is sent.
  detail: (id: string | null) =>
    queryOptions({
      queryKey: [...PLATFORM_KEYS.users, 'detail', id],
      queryFn: id === null ? skipToken : ({ signal }) => platformUsersService.get(id, { signal }),
    }),
};
