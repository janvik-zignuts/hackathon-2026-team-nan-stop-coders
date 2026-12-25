import { useQuery } from '@tanstack/react-query';

import { reportQueries } from '../reportsQueries';
import type { CompareQuery } from '../reportsService';

export const useComparison = (query: CompareQuery | null) => useQuery(reportQueries.compare(query));
