import { useMutation, useQueryClient } from '@tanstack/react-query';

import { organisationsService } from '../organisationsService';
import { refreshAfterChange } from '../refreshAfterChange';

export function useAdjustCredits() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, amount, reason }: { id: string; amount: number; reason: string }) =>
      organisationsService.adjustCredits(id, { amount, reason }),
    // Also after an error: a 409 means it changed elsewhere and the screen is out of date.
    onSettled: () => refreshAfterChange(queryClient),
  });
}
