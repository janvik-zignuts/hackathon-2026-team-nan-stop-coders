import { useQuery } from '@tanstack/react-query';

import { reportQueries } from '../reportsQueries';

export const useReport = (id: string) => useQuery(reportQueries.detail(id));
