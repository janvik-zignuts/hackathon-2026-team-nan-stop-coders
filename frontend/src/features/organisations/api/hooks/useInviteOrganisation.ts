import { useMutation, useQueryClient } from '@tanstack/react-query';

import { organisationsService } from '../organisationsService';
import { refreshAfterChange } from '../refreshAfterChange';

export function useInviteOrganisation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: organisationsService.invite,
    // Not awaited: the invite link must show at once.
    onSuccess: () => void refreshAfterChange(queryClient),
  });
}
