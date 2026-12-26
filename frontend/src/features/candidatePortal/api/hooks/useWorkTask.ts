import { useQuery } from '@tanstack/react-query';

import { workTaskQueries } from '../workTaskQueries';

export const useWorkTask = (attemptId: string) => useQuery(workTaskQueries.one(attemptId));
