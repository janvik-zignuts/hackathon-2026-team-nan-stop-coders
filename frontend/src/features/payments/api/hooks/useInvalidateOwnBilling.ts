import { useQueryClient } from '@tanstack/react-query';

import { ownBillingQueries } from '../ownBillingQueries';

/** An order or payment changes the credits, orders, invoices and history together. */
export function useInvalidateOwnBilling() {
  const queryClient = useQueryClient();
  return () => queryClient.invalidateQueries({ queryKey: ownBillingQueries.all() });
}
