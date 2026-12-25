import { useMutation } from '@tanstack/react-query';

import { plansService } from '../plansService';
import { useInvalidatePlans } from './useInvalidatePlans';

type Variables = Parameters<typeof plansService.update>;

export function useUpdatePlan() {
  const invalidate = useInvalidatePlans();
  return useMutation({
    mutationFn: (variables: Variables) => plansService.update(...variables),
    // Also after a failure: a 404 or 409 means the list is out of date.
    onSettled: invalidate,
  });
}
