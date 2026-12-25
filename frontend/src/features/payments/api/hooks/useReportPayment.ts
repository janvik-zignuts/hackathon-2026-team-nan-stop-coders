import { useMutation } from '@tanstack/react-query';

import { ownBillingService } from '../ownBillingService';
import { useInvalidateOwnBilling } from './useInvalidateOwnBilling';

type Variables = Parameters<typeof ownBillingService.reportPayment>;

export function useReportPayment() {
  const invalidate = useInvalidateOwnBilling();
  return useMutation({
    mutationFn: (variables: Variables) => ownBillingService.reportPayment(...variables),
    // Also after a failure: a 409 means that the page is out of date.
    onSettled: invalidate,
  });
}
