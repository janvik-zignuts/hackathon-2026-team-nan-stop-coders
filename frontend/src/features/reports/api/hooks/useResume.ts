import { useQuery } from '@tanstack/react-query';

import { reportQueries } from '../reportsQueries';

export const useResume = (applicationId: string) => useQuery(reportQueries.resume(applicationId));
