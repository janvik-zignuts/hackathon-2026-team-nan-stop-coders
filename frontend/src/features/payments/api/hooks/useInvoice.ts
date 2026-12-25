import { useQuery } from '@tanstack/react-query';

import { billingQueries } from '../billingQueries';

export const useInvoice = (id: string) => useQuery(billingQueries.invoice(id));
