import { useQuery } from '@tanstack/react-query';

import { reviewQueries } from '../reviewQueries';
import type { PageParams } from '../reviewService';

export const useHistory = (id: string, params: PageParams) => useQuery(reviewQueries.history(id, params));
