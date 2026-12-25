import { useQuery } from '@tanstack/react-query';

import type { PageQuery } from '../../types';
import { reportQueries } from '../reportsQueries';

export const useHistory = (applicationId: string, query: PageQuery) =>
  useQuery(reportQueries.history(applicationId, query));
