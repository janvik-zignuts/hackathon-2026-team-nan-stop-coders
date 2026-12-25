import { useQuery } from '@tanstack/react-query';

import { reportQueries } from '../reportsQueries';

export const useWarnings = (applicationId: string) => useQuery(reportQueries.warnings(applicationId));
