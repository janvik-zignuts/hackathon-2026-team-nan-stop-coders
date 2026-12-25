import { queryOptions, skipToken } from '@tanstack/react-query';

import { usersService } from './usersService';

export const userQueries = {
  all: () => ['users'] as const,
  lists: () => [...userQueries.all(), 'list'] as const,

  list: () =>
    queryOptions({
      queryKey: userQueries.lists(),
      queryFn: ({ signal }) => usersService.list({ signal }),
    }),

  // null means nothing is selected yet, so no request is sent.
  detail: (id: string | null) =>
    queryOptions({
      queryKey: [...userQueries.all(), 'detail', id],
      queryFn: id === null ? skipToken : ({ signal }) => usersService.get(id, { signal }),
    }),
};
