import { useQuery } from '@tanstack/react-query';

import { userQueries } from '../usersQueries';
import type { InviteListParams } from '../usersService';

export const useInvites = (params: InviteListParams) => useQuery(userQueries.inviteList(params));
