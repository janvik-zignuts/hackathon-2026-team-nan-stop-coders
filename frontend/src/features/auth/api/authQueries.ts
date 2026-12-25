import { queryOptions, skipToken } from '@tanstack/react-query';

import { authService } from './authService';

export const authQueries = {
  // null means there is no invite to check, so no request is sent.
  invitePreview: (token: string | null) =>
    queryOptions({
      queryKey: ['auth', 'invite-preview', token],
      queryFn: token === null ? skipToken : ({ signal }) => authService.previewInvite(token, { signal }),
      // A refetch while someone types could replace the form with an error for a passing problem.
      staleTime: Infinity,
    }),
};
