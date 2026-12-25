import { useMutation, useQueryClient } from '@tanstack/react-query';

import type { ApproveOrganisationInput } from '../../schema';
import { organisationQueries } from '../organisationsQueries';
import { organisationsService } from '../organisationsService';

export function useApproveOrganisation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, ...body }: ApproveOrganisationInput & { id: string }) => organisationsService.approve(id, body),
    // Also after an error: a 409 means the status changed elsewhere and the list is out of date.
    onSettled: () => queryClient.invalidateQueries({ queryKey: organisationQueries.lists() }),
  });
}
