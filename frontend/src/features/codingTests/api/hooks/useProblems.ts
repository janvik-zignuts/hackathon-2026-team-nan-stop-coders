import { useQuery } from '@tanstack/react-query';

import { codingTestQueries } from '../codingTestsQueries';

export const useProblems = () => useQuery(codingTestQueries.problems());
