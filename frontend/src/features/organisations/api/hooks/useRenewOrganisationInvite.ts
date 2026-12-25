import { useMutation, useQueryClient } from '@tanstack/react-query';

import { organisationQueries } from '../organisationsQueries';
import { organisationsService } from '../organisationsService';

export function useRenewOrganisationInvite() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: organisationsService.renewInvite,
    // Also after an error: a 409 means the owner has joined since the list was loaded.
    // Not awaited: the new link must show at once.
    onSettled: () => void queryClient.invalidateQueries({ queryKey: organisationQueries.lists() }),
  });
}
