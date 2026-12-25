import { useQuery } from '@tanstack/react-query';

import { reportQueries } from '../reportsQueries';

export const useRatings = (applicationId: string) => useQuery(reportQueries.ratings(applicationId));
