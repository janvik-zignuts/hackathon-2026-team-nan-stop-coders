import { useQuery } from '@tanstack/react-query';

import { reportQueries } from '../reportsQueries';

export const useDecisions = (id: string) => useQuery(reportQueries.decisions(id));
