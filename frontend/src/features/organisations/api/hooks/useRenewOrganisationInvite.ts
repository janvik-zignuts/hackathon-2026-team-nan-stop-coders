import { useMutation, useQueryClient } from '@tanstack/react-query';

import { organisationsService } from '../organisationsService';
import { refreshAfterChange } from '../refreshAfterChange';

export function useRenewOrganisationInvite() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: organisationsService.renewInvite,
    // Also after an error: a 409 means the owner has joined since it was loaded.
    // Not awaited: the new link must show at once.
    onSettled: () => void refreshAfterChange(queryClient),
  });
}
