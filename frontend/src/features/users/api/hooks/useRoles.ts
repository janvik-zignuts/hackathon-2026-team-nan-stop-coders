import { useQuery } from '@tanstack/react-query';

import { userQueries } from '../usersQueries';

export const useRoles = () => useQuery(userQueries.roleList());
