import { useMutation, useQueryClient } from '@tanstack/react-query';

import { organisationQueries } from '../organisationsQueries';
import { organisationsService } from '../organisationsService';
import { refreshAfterChange } from '../refreshAfterChange';

type Variables = Parameters<typeof organisationsService.update>;

export function useUpdateOrganisation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (variables: Variables) => organisationsService.update(...variables),
    onSuccess: (data, [id]) => {
      queryClient.setQueryData(organisationQueries.detail(id).queryKey, data);
      // Not the whole organisation root: the answer is the new detail, so asking for it again is wasted.
      return refreshAfterChange(queryClient, organisationQueries.lists());
    },
  });
}
