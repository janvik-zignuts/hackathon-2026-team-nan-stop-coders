import { useMutation } from '@tanstack/react-query';

import { plansService } from '../plansService';
import { useInvalidatePlans } from './useInvalidatePlans';

export function useCreatePlan() {
  const invalidate = useInvalidatePlans();
  return useMutation({ mutationFn: plansService.create, onSuccess: invalidate });
}
