import { useQuery } from '@tanstack/react-query';

import { userQueries } from '../usersQueries';

export const useUser = (id: string | null) => useQuery(userQueries.detail(id));
