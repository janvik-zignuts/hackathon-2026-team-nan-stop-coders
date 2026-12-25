import { useQuery } from '@tanstack/react-query';

import { attemptQueries } from '../attemptQueries';

export const useAttempt = (id: string) => useQuery(attemptQueries.attempt(id));
