import { useQuery } from '@tanstack/react-query';

import { ownBillingQueries } from '../ownBillingQueries';
import type { PageParams } from '../ownBillingService';

export const useOwnInvoices = (params: PageParams) => useQuery(ownBillingQueries.invoices(params));
