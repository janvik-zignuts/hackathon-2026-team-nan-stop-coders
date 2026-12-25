import { useMutation } from '@tanstack/react-query';

import { ownBillingService } from '../ownBillingService';
import { useInvalidateOwnBilling } from './useInvalidateOwnBilling';

type Variables = Parameters<typeof ownBillingService.confirmOnlinePayment>;

export function useConfirmOnlinePayment() {
  const invalidate = useInvalidateOwnBilling();
  return useMutation({
    mutationFn: (variables: Variables) => ownBillingService.confirmOnlinePayment(...variables),
    // Also after a failure: a 409 means that the page is out of date. Not awaited: the reload can remove the
    // component that called this, and with it the message it still has to show.
    onSettled: () => void invalidate(),
  });
}
