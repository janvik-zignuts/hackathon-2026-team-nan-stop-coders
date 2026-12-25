import { useQuery } from '@tanstack/react-query';

import { ownBillingQueries } from '../ownBillingQueries';
import type { PageParams } from '../ownBillingService';

export const useOwnOrders = (params: PageParams) => useQuery(ownBillingQueries.orders(params));
