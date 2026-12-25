import { useQuery } from '@tanstack/react-query';

import { inviteQueries } from '../invitesQueries';

export const useInvite = (token: string) => useQuery(inviteQueries.detail(token));
