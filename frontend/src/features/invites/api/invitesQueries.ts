import { queryOptions } from '@tanstack/react-query';

import { invitesService } from './invitesService';

export const inviteQueries = {
  detail: (token: string) =>
    queryOptions({
      queryKey: ['invites', 'detail', token],
      queryFn: ({ signal }) => invitesService.get(token, { signal }),
    }),
};
