import { useQuery } from '@tanstack/react-query';

import { codingTestQueries } from '../codingTestsQueries';

export const useCodingReport = (candidateId: string) => useQuery(codingTestQueries.report(candidateId));
