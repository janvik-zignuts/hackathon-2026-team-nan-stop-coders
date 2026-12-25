import { useQuery } from '@tanstack/react-query';

import { billingQueries } from '../billingQueries';
import type { PaymentListParams } from '../billingService';

export const usePayments = (params: PaymentListParams) => useQuery(billingQueries.payments(params));
