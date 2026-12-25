import { useQuery } from '@tanstack/react-query';

import { platformUserQueries } from '../platformUsersQueries';

export const useUser = (id: string | null) => useQuery(platformUserQueries.detail(id));
