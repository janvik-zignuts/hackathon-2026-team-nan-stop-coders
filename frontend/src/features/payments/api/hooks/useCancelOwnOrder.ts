import { useMutation } from '@tanstack/react-query';

import { ownBillingService } from '../ownBillingService';
import { useInvalidateOwnBilling } from './useInvalidateOwnBilling';

export function useCancelOwnOrder() {
  const invalidate = useInvalidateOwnBilling();
  return useMutation({
    mutationFn: ownBillingService.cancelOrder,
    // Also after a failure: a 409 means that the page is out of date. Not awaited: the reload can remove the
    // component that called this, and with it the message it still has to show.
    onSettled: () => void invalidate(),
  });
}
