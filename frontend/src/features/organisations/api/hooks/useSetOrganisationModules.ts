import { useMutation, useQueryClient } from '@tanstack/react-query';

import { organisationsService } from '../organisationsService';
import { refreshAfterChange } from '../refreshAfterChange';

export function useSetOrganisationModules() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, modules }: { id: string; modules: string[] }) => organisationsService.setModules(id, modules),
    // Also after an error: a 409 means it changed elsewhere and the screen is out of date.
    onSettled: () => refreshAfterChange(queryClient),
  });
}
