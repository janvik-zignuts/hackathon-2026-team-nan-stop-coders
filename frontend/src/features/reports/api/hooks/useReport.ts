import { useQuery } from '@tanstack/react-query';

import { reportQueries } from '../reportsQueries';

export const useReport = (applicationId: string) => useQuery(reportQueries.detail(applicationId));
