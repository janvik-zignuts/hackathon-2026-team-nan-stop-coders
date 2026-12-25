import { useQuery } from '@tanstack/react-query';

import { userQueries } from '../usersQueries';
import type { PageParams } from '../usersService';

export const useMembers = (params: PageParams) => useQuery(userQueries.list(params));
