import { useQuery } from '@tanstack/react-query';

import { platformUserQueries } from '../platformUsersQueries';
import type { UserListParams } from '../platformUsersService';

export const useUsers = (params: UserListParams) => useQuery(platformUserQueries.list(params));
