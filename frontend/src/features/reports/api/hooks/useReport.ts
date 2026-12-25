import { useQuery } from '@tanstack/react-query';

import { reportQueries } from '../reportsQueries';

export const useReport = (candidateId: string) => useQuery(reportQueries.detail(candidateId));
