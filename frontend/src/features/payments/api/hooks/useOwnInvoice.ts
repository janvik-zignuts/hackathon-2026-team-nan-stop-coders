import { useQuery } from '@tanstack/react-query';

import { ownBillingQueries } from '../ownBillingQueries';

export const useOwnInvoice = (id: string) => useQuery(ownBillingQueries.invoice(id));
