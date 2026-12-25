import { useMutation, useQueryClient } from '@tanstack/react-query';

import { ownBillingQueries } from '../ownBillingQueries';
import { ownBillingService } from '../ownBillingService';
import { useInvalidateOwnBilling } from './useInvalidateOwnBilling';

export function useCreateOrder() {
  const queryClient = useQueryClient();
  const invalidate = useInvalidateOwnBilling();
  return useMutation({
    mutationFn: ownBillingService.createOrder,
    // At once, because the next page pays this order and must not find none.
    onSuccess: (open_order) => {
      queryClient.setQueryData(
        ownBillingQueries.overview().queryKey,
        (current) => current && { ...current, open_order },
      );
    },
    // Also after a failure: a 409 means that the page is out of date.
    onSettled: () => void invalidate(),
  });
}
