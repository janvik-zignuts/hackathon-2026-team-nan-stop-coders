import { useQuery } from '@tanstack/react-query';

import { userQueries } from '../usersQueries';

export const useAccessOptions = () => useQuery(userQueries.accessOptions());
