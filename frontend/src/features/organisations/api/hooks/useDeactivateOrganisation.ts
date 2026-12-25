import { useMutation, useQueryClient } from '@tanstack/react-query';

import { organisationsService } from '../organisationsService';
import { refreshAfterChange } from '../refreshAfterChange';

export function useDeactivateOrganisation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, reason }: { id: string; reason: string }) => organisationsService.deactivate(id, reason),
    // Also after an error: a 409 means it changed elsewhere and the screen is out of date.
    onSettled: () => refreshAfterChange(queryClient),
  });
}
