import { useQuery } from '@tanstack/react-query';

import { authQueries } from '../authQueries';

export const useInvitePreview = (token: string | null) => useQuery(authQueries.invitePreview(token));
