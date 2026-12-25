import { useQuery } from '@tanstack/react-query';

import type { PageQuery } from '../../types';
import { reportQueries } from '../reportsQueries';

export const useMessages = (applicationId: string, query: PageQuery) =>
  useQuery(reportQueries.messages(applicationId, query));
