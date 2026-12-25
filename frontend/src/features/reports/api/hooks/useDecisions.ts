import { useQuery } from '@tanstack/react-query';

import type { PageQuery } from '../../types';
import { reportQueries } from '../reportsQueries';

export const useDecisions = (applicationId: string, query: PageQuery) =>
  useQuery(reportQueries.decisions(applicationId, query));
