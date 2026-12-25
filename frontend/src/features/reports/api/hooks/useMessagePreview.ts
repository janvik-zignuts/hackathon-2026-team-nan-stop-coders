import { useQuery } from '@tanstack/react-query';

import type { PreviewBody } from '../../types';
import { reportQueries } from '../reportsQueries';

export const useMessagePreview = (applicationId: string, body: PreviewBody | null) =>
  useQuery(reportQueries.messagePreview(applicationId, body));
