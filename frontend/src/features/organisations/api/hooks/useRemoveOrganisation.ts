import { useMutation, useQueryClient } from '@tanstack/react-query';

import { organisationQueries } from '../organisationsQueries';
import { organisationsService } from '../organisationsService';
import { refreshAfterChange } from '../refreshAfterChange';

export function useRemoveOrganisation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: organisationsService.remove,
    // After a success only the lists: asking for the deleted organisation again would answer 404.
    // After an error everything: it changed elsewhere.
    onSettled: (_data, error) =>
      refreshAfterChange(queryClient, error ? organisationQueries.all() : organisationQueries.lists()),
  });
}
