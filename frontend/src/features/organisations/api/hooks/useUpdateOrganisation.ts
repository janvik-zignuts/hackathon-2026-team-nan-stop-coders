import { useMutation, useQueryClient } from '@tanstack/react-query';

import { organisationQueries } from '../organisationsQueries';
import { organisationsService } from '../organisationsService';

type Variables = Parameters<typeof organisationsService.update>;

export function useUpdateOrganisation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (variables: Variables) => organisationsService.update(...variables),
    onSuccess: (data, [id]) => {
      queryClient.setQueryData(organisationQueries.detail(id).queryKey, data);
      return queryClient.invalidateQueries({ queryKey: organisationQueries.lists() });
    },
  });
}
