import { useQuery } from '@tanstack/react-query';

import { ownBillingQueries } from '../ownBillingQueries';
import type { PageParams } from '../ownBillingService';

export const useCreditHistory = (params: PageParams) => useQuery(ownBillingQueries.creditHistory(params));
