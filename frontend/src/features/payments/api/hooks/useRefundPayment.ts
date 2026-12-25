import { useMutation } from '@tanstack/react-query';

import { billingService } from '../billingService';
import { useInvalidateBilling } from './useInvalidateBilling';

type Variables = Parameters<typeof billingService.refund>;

export function useRefundPayment() {
  const invalidate = useInvalidateBilling();
  return useMutation({
    mutationFn: (variables: Variables) => billingService.refund(...variables),
    // Also after a failure: a 409 or a lost answer can mean that the money did go back.
    onSettled: invalidate,
  });
}
