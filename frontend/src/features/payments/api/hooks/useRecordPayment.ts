import { useMutation } from '@tanstack/react-query';

import { billingService } from '../billingService';
import { useInvalidateBilling } from './useInvalidateBilling';

type Variables = Parameters<typeof billingService.recordPayment>;

export function useRecordPayment() {
  const invalidate = useInvalidateBilling();
  return useMutation({
    mutationFn: (variables: Variables) => billingService.recordPayment(...variables),
    // Also after a failure: a 404 or 409 means the lists are out of date.
    onSettled: invalidate,
  });
}
