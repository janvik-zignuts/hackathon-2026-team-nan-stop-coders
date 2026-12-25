import { useQuery } from '@tanstack/react-query';

import type { PageQuery } from '../../types';
import { reportQueries } from '../reportsQueries';

export const useNotes = (applicationId: string, query: PageQuery) =>
  useQuery(reportQueries.notes(applicationId, query));
