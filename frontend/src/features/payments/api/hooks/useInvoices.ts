import { useQuery } from '@tanstack/react-query';

import { billingQueries } from '../billingQueries';
import type { InvoiceListParams } from '../billingService';

export const useInvoices = (params: InvoiceListParams) => useQuery(billingQueries.invoices(params));
