import { useMutation, useQueryClient } from '@tanstack/react-query';

import { organisationQueries } from '../organisationsQueries';
import { organisationsService } from '../organisationsService';

export function useInviteOrganisation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: organisationsService.invite,
    // Not awaited: the invite link must show at once.
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: organisationQueries.lists() }),
  });
}
