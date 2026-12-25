import { useQuery } from '@tanstack/react-query';

import { userQueries } from '../usersQueries';

// One hook for each API action: useMutation to write, useQuery to read.
export const useUsers = () => useQuery(userQueries.list());
