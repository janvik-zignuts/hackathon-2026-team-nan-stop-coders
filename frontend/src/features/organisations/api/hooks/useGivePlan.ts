import { useMutation, useQueryClient } from '@tanstack/react-query';

import { organisationsService } from '../organisationsService';
import { refreshAfterChange } from '../refreshAfterChange';
import type { PlanGrant } from '../../types';

export function useGivePlan() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, grant }: { id: string; grant: PlanGrant }) => organisationsService.givePlan(id, grant),
    // Also after an error: a 409 means it changed elsewhere and the screen is out of date.
    onSettled: () => refreshAfterChange(queryClient),
  });
}
