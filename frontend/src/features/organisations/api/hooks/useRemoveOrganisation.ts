import { useMutation, useQueryClient } from '@tanstack/react-query';

import { organisationQueries } from '../organisationsQueries';
import { organisationsService } from '../organisationsService';

export function useRemoveOrganisation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: organisationsService.remove,
    // Also after an error: a 409 means the status changed elsewhere and the list is out of date.
    onSettled: () => queryClient.invalidateQueries({ queryKey: organisationQueries.lists() }),
  });
}
