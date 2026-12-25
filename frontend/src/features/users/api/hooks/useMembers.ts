import { useQuery } from '@tanstack/react-query';

import { userQueries } from '../usersQueries';
import type { MemberListParams } from '../usersService';

export const useMembers = (params: MemberListParams) => useQuery(userQueries.list(params));
