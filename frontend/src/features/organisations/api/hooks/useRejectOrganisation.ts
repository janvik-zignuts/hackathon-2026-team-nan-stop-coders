import { useMutation, useQueryClient } from '@tanstack/react-query';

import type { RejectOrganisationInput } from '../../schema';
import { organisationQueries } from '../organisationsQueries';
import { organisationsService } from '../organisationsService';

export function useRejectOrganisation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, ...body }: RejectOrganisationInput & { id: string }) => organisationsService.reject(id, body),
    // Also after an error: a 409 means the status changed elsewhere and the list is out of date.
    onSettled: () => queryClient.invalidateQueries({ queryKey: organisationQueries.lists() }),
  });
}
