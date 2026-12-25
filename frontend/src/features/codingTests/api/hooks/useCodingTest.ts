import { useQuery } from '@tanstack/react-query';

import { codingTestQueries } from '../codingTestsQueries';

export const useCodingTest = () => useQuery(codingTestQueries.test());
