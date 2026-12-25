import { useQuery } from '@tanstack/react-query';

import { codingTestQueries } from '../codingTestsQueries';

export const useProblem = (id: string) => useQuery(codingTestQueries.problem(id));
