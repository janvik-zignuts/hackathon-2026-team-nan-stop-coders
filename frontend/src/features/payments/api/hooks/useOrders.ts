import { useQuery } from '@tanstack/react-query';

import { billingQueries } from '../billingQueries';
import type { OrderListParams } from '../billingService';

export const useOrders = (params: OrderListParams) => useQuery(billingQueries.orders(params));
