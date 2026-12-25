import { useQuery } from '@tanstack/react-query';

import { reviewQueries } from '../reviewQueries';
import type { DeletionListParams } from '../reviewService';

export const useDeletionRequests = (params: DeletionListParams) => useQuery(reviewQueries.deletionRequests(params));
